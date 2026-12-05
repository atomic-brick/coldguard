"""The emulated store, driven through the same interfaces an operator or attacker would use."""

import pytest

from coldguard import fleet
from coldguard.protocols.modbus import ModbusClient, ModbusError
from coldguard.protocols.registers import BY_NAME, decode, encode
from coldguard.sim.emulator import Fleet, SiteEmulator, call


@pytest.fixture(scope="module")
def devices():
    return fleet.devices()


@pytest.fixture
def h1(devices):
    site = SiteEmulator("H1", devices["H1"]).start(clock=False)   # time moves only via advance()
    yield site
    site.stop()


def login(site, password):
    status, body = call("POST", site.urls["supervisor"] + "/api/login", {"user": "admin", "password": password})
    return body["token"] if status == 200 else None


def modbus(site):
    host, port = site.urls["modbus"].split(":")
    return ModbusClient(host, int(port))


def test_modbus_addresses_unique_per_site(devices):
    for sid, spec in devices.items():
        addrs = [u["address"] for u in spec["units"]]
        assert len(addrs) == len(set(addrs)), sid


def test_only_s1_has_default_credentials(devices):
    with Fleet(devices).start(clock=False) as f:
        assert login(f.sites["S1"], "admin")                       # XWEB-style default admin/admin
        assert login(f.sites["S2"], "admin") is None
        assert login(f.sites["H1"], "admin") is None


def test_supervisor_requires_login(h1):
    assert call("GET", h1.urls["supervisor"] + "/api/units")[0] == 401
    assert call("GET", h1.urls["supervisor"] + "/api/info")[0] == 200    # banner is public, as on real units


def test_holds_setpoint_over_a_day(h1):
    h1.advance(24 * 3600)
    for c in h1.units.values():
        assert abs(c.true_air_c - c.cfg.setpoint_c) < 4, c.unit_id


def test_http_parameter_write_logs_operation_and_user(h1):
    tok = login(h1, "S3cure-H1")
    status, body = call("POST", h1.urls["supervisor"] + "/api/units/U07/params", {"setpoint_c": 12}, tok)
    assert status == 200 and body["applied"] == {"setpoint_c": 12.0}
    events = call("GET", h1.urls["supervisor"] + "/api/events", token=tok)[1]
    assert events[-1] == {"t": 0, "user": "admin", "operation": "set_setpoint",
                          "detail": {"unit": "U07", "setpoint_c": 12.0}}


def test_controller_ceiling_rejects_over_http_and_modbus(h1):
    tok = login(h1, "S3cure-H1")
    assert call("POST", h1.urls["supervisor"] + "/api/units/U07/params", {"setpoint_c": 60}, tok)[0] == 400
    m = modbus(h1)
    try:
        with pytest.raises(ModbusError):
            m.write_single(1, 0, encode(BY_NAME["setpoint_c"], 60.0))     # EKC 202 ceiling is +50
        m.write_single(1, 0, encode(BY_NAME["setpoint_c"], 50.0))         # ... but +50 is accepted
    finally:
        m.close()
    assert h1.units["U07"].cfg.setpoint_c == 50.0


def test_modbus_write_warms_the_case(h1):
    m = modbus(h1)
    try:
        m.write_single(1, 0, encode(BY_NAME["setpoint_c"], 20.0))
        h1.advance(6 * 3600)
        air = decode(BY_NAME["reported_air_c"], m.read_holding(1, 100, 1)[0])
    finally:
        m.close()
    assert air > 15


def test_silenced_alarm_and_cleared_history(h1):
    tok = login(h1, "S3cure-H1")
    sup = h1.urls["supervisor"]
    assert call("POST", sup + "/api/units/U07/params", {"alarm_enabled": 0, "setpoint_c": 20}, tok)[0] == 200
    assert call("POST", sup + "/api/notify", {"enabled": False}, tok)[1]["enabled"] is False
    h1.advance(3 * 3600)
    assert h1.units["U07"].alarm_active is False                         # silenced: no alarm at ~20 °C
    assert call("POST", sup + "/api/history/clear", {}, tok)[0] == 200
    assert [e["operation"] for e in call("GET", sup + "/api/events", token=tok)[1]] == ["clear_history"]


def test_independent_sensor_sees_through_denial_of_view(h1):
    h1.units["U07"].report_override = 4.0                                # controller lies
    h1.units["U07"].set_param("setpoint_c", 20.0)
    h1.advance(4 * 3600)
    m = modbus(h1)
    try:
        reported = decode(BY_NAME["reported_air_c"], m.read_holding(1, 100, 1)[0])
    finally:
        m.close()
    truth = call("GET", h1.urls["sensors"] + "/sensors")[1]["T-U07"]["air_c"]
    assert reported == 4.0 and truth > 15


def test_debug_modbus_tool_and_start_defrost(h1):
    tok = login(h1, "S3cure-H1")
    sup = h1.urls["supervisor"]
    raw = encode(BY_NAME["defrost_term_c"], 20.0)
    assert call("POST", sup + "/api/debug/modbus", {"unit": 2, "register": 4, "value": raw}, tok)[0] == 200
    assert h1.units["U08"].cfg.defrost_term_c == 20.0
    assert call("POST", sup + "/api/units/U08/defrost", {}, tok)[0] == 200
    h1.advance(30)
    assert h1.units["U08"].state == "defrost"


def test_units_without_sensor(devices):
    no_sensor = {u["unit_id"] for s in devices.values() for u in s["units"] if not u["sensor"]}
    assert no_sensor == {"U05", "U06", "U10"}
