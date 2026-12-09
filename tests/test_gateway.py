"""The gateway end to end: real HTTP and Modbus through ColdGuard to the emulated fleet."""

import pytest

from coldguard import scenes
from coldguard.protocols.modbus import ModbusClient, ModbusError
from coldguard.protocols.registers import BY_NAME, decode, encode
from coldguard.sim.emulator import call


@pytest.fixture
def env():
    with scenes.environment() as e:
        yield e


def login(gw_site, who=scenes.STOLEN):
    return call("POST", gw_site.urls["supervisor"] + "/api/login", {"user": who[0], "password": who[1]})[1]["token"]


def device_setpoint(fleet, site="H1", address=1):
    return scenes._setpoint_on_device(fleet.sites[site], address)


def test_day3_tripwire():
    """Valid login -> harmful setpoint -> harm path to the red cells -> BLOCK; contents edges off -> ALLOW."""
    lines = []
    a = scenes.attack(out=lines.append)
    assert a["verdicts"] == ["BLOCK", "BLOCK"] and a["device_setpoint"] == 4.0
    c1 = next(c for c in a["first"]["checks"] if c["id"] == "C1")
    assert c1["paths"][0][:2] == ["U07", "B17"] and c1["paths"][0][-2:] == ["edqm_rbc", "FR"]
    b = scenes.ablation(out=lines.append)
    assert b == {"verdict": "ALLOW", "device_setpoint": 20.0}


def test_restock_scene():
    r = scenes.restock(out=lambda _: None)
    assert r == {"verdicts": ["BLOCK", "HOLD", "ALLOW"], "device_setpoint": 12.0}


def test_gateway_requires_its_own_login(env):
    fleet, gw, _ = env
    h1 = gw.sites["H1"]
    assert call("GET", h1.urls["supervisor"] + "/api/units")[0] == 401
    assert call("POST", h1.urls["supervisor"] + "/api/login", {"user": "admin", "password": "S3cure-H1"})[0] == 403
    status, info = call("GET", h1.urls["supervisor"] + "/api/info")
    assert status == 200 and info["guarded_by"] == "ColdGuard gateway"


def test_reads_pass_through_after_login(env):
    fleet, gw, _ = env
    token = login(gw.sites["H1"], scenes.LAB_MANAGER)
    status, units = call("GET", gw.sites["H1"].urls["supervisor"] + "/api/units", token=token)
    assert status == 200 and {u["unit_id"] for u in units} == {"U07", "U08", "U09"}


def test_red_operation_is_held_not_applied(env):
    fleet, gw, _ = env
    token = login(gw.sites["H1"], ("P5", "demo-p5"))
    status, body = call("POST", gw.sites["H1"].urls["supervisor"] + "/api/users",
                        {"user": "intruder", "password": "x"}, token)
    assert status == 202 and body["verdict"] == "HOLD"
    assert "intruder" not in fleet.sites["H1"].users
    assert "password" not in body["proposal"]["params"]          # secrets never reach the graph


def test_silencing_alarms_is_blocked(env):
    fleet, gw, _ = env
    token = login(gw.sites["H1"], ("P5", "demo-p5"))
    status, body = call("POST", gw.sites["H1"].urls["supervisor"] + "/api/notify", {"enabled": False}, token)
    assert status == 403 and fleet.sites["H1"].notify["enabled"] is True


def test_unknown_parameter_and_unit_are_refused(env):
    fleet, gw, _ = env
    url = gw.sites["H1"].urls["supervisor"]
    token = login(gw.sites["H1"], scenes.LAB_MANAGER)
    assert call("POST", url + "/api/units/U07/params", {"evil_c": 1}, token)[0] == 400
    assert call("POST", url + "/api/units/U07/params", {"setpoint_c": "4; DROP"}, token)[0] == 400
    assert call("POST", url + "/api/units/U01/params", {"setpoint_c": 4}, token)[0] == 404   # U01 is at S1
    assert call("POST", url + "/api/units/U07/params", {"setpoint_c": 4.5, "alarm_high_c": 6}, token)[0] == 400


def test_modbus_reads_pass_and_anonymous_writes_are_blocked(env):
    fleet, gw, _ = env
    host, port = gw.sites["H1"].urls["modbus"].split(":")
    m = ModbusClient(host, int(port))
    try:
        assert decode(BY_NAME["setpoint_c"], m.read_holding(1, 0, 1)[0]) == 4.0
        with pytest.raises(ModbusError) as e:
            m.write_single(1, 0, encode(BY_NAME["setpoint_c"], 20.0))   # Modbus has no login: no authority path
        assert e.value.code == 1
        with pytest.raises(ModbusError):
            m.read_holding(9, 0, 1)                                     # no such unit behind the gateway
    finally:
        m.close()
    assert device_setpoint(fleet) == 4.0
    d = gw.sites["H1"].decisions[-1]
    assert d.proposal.source == "modbus" and d.verdict == "BLOCK"


def test_modbus_write_with_a_configured_identity_is_judged_on_contents(env):
    fleet, gw, _ = env
    site = gw.sites["H1"]
    site.modbus_person = "P3"                                           # e.g. the lab's BMS service account
    host, port = site.urls["modbus"].split(":")
    m = ModbusClient(host, int(port))
    try:
        m.write_single(1, 0, encode(BY_NAME["setpoint_c"], 4.5))
        with pytest.raises(ModbusError):
            m.write_single(1, 0, encode(BY_NAME["setpoint_c"], 12.0))
    finally:
        m.close()
    assert device_setpoint(fleet) == 4.5


def test_every_decision_is_recorded_in_the_graph(env):
    fleet, gw, worker = env
    token = login(gw.sites["H1"])
    call("POST", gw.sites["H1"].urls["supervisor"] + "/api/units/U07/params", {"setpoint_c": 20}, token)
    rows = worker.call(lambda c: c.execute(
        "MATCH (e:Evaluation)-[:OF]->(ch:Change)-[:BY]->(p:Person) "
        "MATCH (ch)-[:ON]->(u:Unit) RETURN e.verdict AS v, ch.status AS s, p.id AS p, u.id AS u").fetchall())
    assert rows == [{"v": "BLOCK", "s": "block", "p": "P4", "u": "U07"}]
