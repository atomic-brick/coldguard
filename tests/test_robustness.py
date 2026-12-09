"""Robustness features: update gate with versions, hashes and a fallback image;
fail closed with standard error codes; a heartbeat that watches the guard itself; versioned, checked messages;
the guard's own updates with rollback; a controller adapter layer."""

import json
import threading
import time
from datetime import datetime
from pathlib import Path

import pytest

from coldguard import errors, graphio, scenes, store
from coldguard import guardupdate as gu
from coldguard.aggregate import SyncRejected, export_message, merge_message, verify_message
from coldguard.fleet import GUARD_CHECKS
from coldguard.fleetchecks import assess_update
from coldguard.protocols.modbus import DEVICE_FAILURE, ModbusClient, ModbusError
from coldguard.protocols.registers import BY_NAME, encode
from coldguard.selfwatch import SelfWatch
from coldguard.sim.emulator import call

THU = datetime(2026, 12, 10, 7, 30)
EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
EKC = "EKC 202 (emulated)"
NO_C2 = [c for c in GUARD_CHECKS if c != "C2"]


@pytest.fixture
def conn(tmp_path):
    c = graphio.connect(tmp_path / "store")
    graphio.load_seed(c, store.SEED.read_text(encoding="utf-8"))
    yield c
    c.close()


@pytest.fixture
def env():
    with scenes.environment() as e:
        yield e


def _ex(name):
    return json.loads((EXAMPLES / name).read_text(encoding="utf-8"))


def _fw(conn, ctl):
    return conn.execute("MATCH (c:Controller {id: $c}) OPTIONAL MATCH (c)-[:RUNS]->(r:Version) "
                        "OPTIONAL MATCH (c)-[:HAS_FALLBACK]->(f:Version) RETURN r.version AS run, f.version AS fb",
                        {"c": ctl}).fetchall()[0]


# ---- C7: versions, hashes, downgrades, lifeboat ----------------------------------------------------------
def test_single_bank_update_is_held_for_no_lifeboat(conn):
    r = assess_update(conn, _ex("update_xr60_1.1.json"), at=THU, record=False)
    assert r["verdict"] == "HOLD" and "no lifeboat" in r["headline"]


def test_tampered_image_hash_is_blocked(conn):
    r = assess_update(conn, _ex("update_tampered_2.3.json"), at=THU, record=False)
    assert r["verdict"] == "BLOCK" and "image hash" in r["headline"]


def test_an_update_without_an_image_hash_says_the_image_was_not_checked(conn):
    # Nothing in ColdGuard hashes a firmware image (the fleet is emulated: an update names a version, and the
    # gateway's firmware request carries only that version), so the gate must not claim that something did.
    u = _ex("update_firmware_2.2.json")
    assert "image_sha256" not in u
    u.update(u.pop("stages")[1])                                     # the canary stage, in order
    notes = " ".join(assess_update(conn, u, at=THU, record=False)["notes"])
    assert "gateway hashes" not in notes
    assert "image itself was not checked" in notes


def test_unpublished_version_is_blocked(conn):
    u = {"id": "UPD-X", "version": "4.7", "vendor": "Danfoss", "signed_by": "P7", "targets": [EKC], "sets": {},
         "stage": "canary", "stores": ["H1"]}
    r = assess_update(conn, u, at=THU, record=False)
    assert r["verdict"] == "BLOCK" and "not a release" in r["headline"]


def test_install_keeps_a_fallback_and_downgrade_needs_rollback(conn):
    u = {"id": "UPD-EKC-2.1", "version": "2.1", "vendor": "Danfoss", "signed_by": "P7", "targets": [EKC],
         "sets": {}, "stage": "canary", "stores": ["H1"]}
    assert assess_update(conn, u, at=THU)["verdict"] == "ALLOW"
    assert _fw(conn, "CTL-U07") == {"run": "2.1", "fb": "1.0"}
    down = {**u, "id": "UPD-EKC-1.0", "version": "1.0"}
    r = assess_update(conn, down, at=THU, record=False)
    assert r["verdict"] == "BLOCK" and "downgrade" in r["headline"]
    r = assess_update(conn, {**down, "rollback": True}, at=THU, record=False)
    assert r["verdict"] == "ALLOW"


# ---- error codes ------------------------------------------------------------------------------------------
def test_error_codes_match_relate_exit_codes():
    assert errors.exit_code("OK") == 0 and errors.exit_code("BAD_REQUEST") == 2
    assert errors.exit_code("CONFLICT") == 5 and errors.exit_code("REFUSED") == 6 and errors.exit_code("TIMEOUT") == 7
    assert errors.http("GUARD_UNAVAILABLE") == 503
    assert errors.body("REFUSED", "no") == {"code": "REFUSED", "error": "no"}


# ---- fail closed --------------------------------------------------------------------------------------------
def _login(site, who=scenes.LAB_MANAGER):
    return call("POST", site.urls["supervisor"] + "/api/login", {"user": who[0], "password": who[1]})[1]["token"]


def test_guard_that_cannot_judge_refuses_and_applies_nothing(env):
    fleet, gw, worker = env
    h1 = gw.sites["H1"]
    tok = _login(h1)
    worker.close()                                           # the graph is gone
    s, b = call("POST", h1.urls["supervisor"] + "/api/units/U07/params", {"setpoint_c": 4.5}, tok)
    assert s == 503 and b["code"] == "GUARD_UNAVAILABLE"
    assert scenes._setpoint_on_device(fleet.sites["H1"], 1) == 4.0


def test_failsafe_refuses_http_and_modbus_and_health_says_so(env):
    fleet, gw, _ = env
    h1 = gw.sites["H1"]
    tok = _login(h1)
    gw.set_failsafe("test")
    assert call("GET", h1.urls["supervisor"] + "/api/coldguard/health")[1] == {"ok": False, "failsafe": "test", "site": "H1"}
    s, b = call("POST", h1.urls["supervisor"] + "/api/units/U07/params", {"setpoint_c": 4.5}, tok)
    assert s == 503 and b["code"] == "GUARD_UNAVAILABLE"
    h1.modbus_person = "P3"
    host, port = h1.urls["modbus"].split(":")
    m = ModbusClient(host, int(port))
    try:
        with pytest.raises(ModbusError) as e:
            m.write_single(1, 0, encode(BY_NAME["setpoint_c"], 4.5))
        assert e.value.code == DEVICE_FAILURE
    finally:
        m.close()
    gw.clear_failsafe()
    s, b = call("POST", h1.urls["supervisor"] + "/api/units/U07/params", {"setpoint_c": 4.5}, tok)
    assert s == 200 and scenes._setpoint_on_device(fleet.sites["H1"], 1) == 4.5


def test_refusal_bodies_carry_a_code(env):
    _, gw, _ = env
    h1 = gw.sites["H1"]
    s, b = call("POST", h1.urls["supervisor"] + "/api/units/U07/params", {"setpoint_c": 20}, _login(h1, scenes.STOLEN))
    assert s == 403 and b["code"] == "REFUSED" and b["verdict"] == "BLOCK"
    s, b = call("POST", h1.urls["supervisor"] + "/api/units/U07/params", {"setpoint_c": "warm"}, _login(h1))
    assert s == 400 and b["code"] == "BAD_REQUEST"


# ---- heartbeat ---------------------------------------------------------------------------------------------
def test_heartbeat_beats_only_when_everything_answers_and_trips_closed(env):
    _, gw, worker = env
    env.poll()
    sw = SelfWatch(gw, worker, env.watchdog, timeout_s=0.0)
    assert sw.check_once()["beat"]
    env.watchdog.last_poll_wall = time.monotonic() - 10_000     # the watchdog stopped polling
    r = sw.check_once()
    assert not r["beat"] and "watchdog" in r["failures"][0] and r["tripped"]
    assert all(g.failsafe for g in gw.sites.values())
    env.watchdog.last_poll_wall = time.monotonic()
    assert not sw.check_once()["beat"]                          # stays closed until a person clears it
    sw.clear("P5")
    assert sw.check_once()["beat"] and not any(g.failsafe for g in gw.sites.values())


def test_heartbeat_catches_a_hung_graph(env):
    _, gw, worker = env
    env.poll()
    sw = SelfWatch(gw, worker, env.watchdog, timeout_s=0.0)
    t = threading.Thread(target=lambda: worker.call(lambda c: time.sleep(3)), daemon=True)
    t.start()
    time.sleep(0.1)
    r = sw.check_once()
    t.join()
    assert r["tripped"] and "graph" in r["failures"][0]


# ---- sync messages -----------------------------------------------------------------------------------------
def _scene_store():
    with scenes.environment("approvals"):
        pass
    scenes.approvals(out=lambda *_: None)
    return store.RUNTIME / "scenes" / "approvals"


def test_sync_message_is_versioned_and_hash_checked(tmp_path):
    msg = export_message("approvals", _scene_store())
    verify_message(msg)
    assert msg["protocol"] == "coldguard-sync/1" and msg["payload"]["nodes"]
    tampered = json.loads(json.dumps(msg, default=str))
    tampered["payload"]["nodes"][0]["props"]["verdict"] = "ALLOW-ish"
    with pytest.raises(SyncRejected, match="hash"):
        verify_message(tampered)
    with pytest.raises(SyncRejected, match="protocol"):
        verify_message({**msg, "protocol": "coldguard-sync/2"})
    dest = graphio.connect(tmp_path / "dest")
    graphio.load_seed(dest, store.SEED.read_text(encoding="utf-8"))
    try:
        with pytest.raises(SyncRejected):
            merge_message(tampered, dest)
        assert not dest.execute("MATCH (e:Evaluation) RETURN e").fetchall()      # nothing merged
        assert merge_message(msg, dest)["nodes"] > 0
    finally:
        dest.close()


# ---- the guard's own updates -------------------------------------------------------------------------------
def test_release_dropping_a_check_is_held_with_exposure(conn):
    r = gu.release("1.1", NO_C2, "P5", "canary", ["S1"])
    a = gu.assess(conn, r)
    assert a["verdict"] == "HOLD" and a["dropped"] == ["C2"] and a["exposed"]["C2"]["batches"]
    assert gu.install(conn, r, THU)["installed"] == []                         # not without approvals
    with pytest.raises(Exception, match="not independent"):
        gu.install(conn, r, THU, approvals=["P1", "P6"])                       # both via store_manager
    done = gu.install(conn, r, THU, approvals=["P1", "P4"])
    assert done["installed"] and gu.running(conn, "S1")["running"] == "1.1"
    assert gu.ablations(conn, "S1") == {"racks"} and gu.ablations(conn, "S2") == frozenset()


def test_release_signer_hash_and_stage_are_checked(conn):
    assert "security_lead" in gu.assess(conn, gu.release("1.1", GUARD_CHECKS, "P7", "canary", ["S1"]))["headline"]
    forged = {**gu.release("1.1", GUARD_CHECKS, "P5", "canary", ["S1"]), "checks": NO_C2}
    assert gu.assess(conn, forged)["verdict"] == "BLOCK"
    assert gu.assess(conn, gu.release("1.1", GUARD_CHECKS, "P5", "all", []))["verdict"] == "BLOCK"
    assert gu.assess(conn, gu.release("1.1", GUARD_CHECKS, "P5", "canary", ["S1", "S2"]))["verdict"] == "BLOCK"


def test_no_guard_update_during_an_open_incident(conn):
    conn.execute("MATCH (u:Unit {id: 'U01'}) CREATE (:Change {id: 'CH-x'})-[:ON]->(u)")
    conn.execute("MATCH (c:Change {id: 'CH-x'}) CREATE (c)-[:PART_OF]->(:Incident {id: 'INC-x', status: 'open'})")
    a = gu.assess(conn, gu.release("1.1", GUARD_CHECKS, "P5", "canary", ["S1"]))
    assert a["verdict"] == "HOLD" and "INC-x" in a["headline"]
    assert gu.install(conn, gu.release("1.1", GUARD_CHECKS, "P5", "canary", ["S1"]), THU,
                      approvals=["P1", "P4"])["installed"] == []
    assert gu.assess(conn, gu.release("1.1", GUARD_CHECKS, "P5", "canary", ["S2"]))["verdict"] == "ALLOW"


def test_broken_release_rolls_back_to_its_fallback(conn):
    r = gu.release("1.2", GUARD_CHECKS, "P5", "canary", ["S2"], config={"decide_timeout_s": 0.0})
    out = gu.install(conn, r, THU)
    assert not out["installed"] and out["rolled_back"][0]["now_running"] == "1.0"
    assert gu.running(conn, "S2") == {"running": "1.0", "fallback": "0.9", "checks": GUARD_CHECKS}


def test_scene_guard_update_and_failsafe():
    assert scenes.guard_update(out=lambda *_: None) == {"held": ["C2"], "s1": "1.1", "s2": "1.0"}
    assert scenes.failsafe(out=lambda *_: None) == {"refused": 503, "code": "GUARD_UNAVAILABLE", "after_clear": "ALLOW"}


def test_gateway_runs_the_checks_its_release_lists(env):
    _, gw, worker = env
    worker.call(gu.install, gu.release("1.1", NO_C2, "P5", "canary", ["S1"]), THU, approvals=["P1", "P4"])
    s1 = gw.sites["S1"]
    s, b = call("POST", s1.urls["supervisor"] + "/api/units/U01/defrost", {}, _login(s1, ("P1", "demo-p1")))
    c2 = next(c for c in b["checks"] if c["id"] == "C2")
    assert "hidden" in c2["reason"]                     # 1.1 doesn't run C2 at S1
    s2 = gw.sites["S2"]
    s, b = call("POST", s2.urls["supervisor"] + "/api/units/U05/defrost", {}, _login(s2, ("P2", "demo-p2")))
    assert "hidden" not in next(c for c in b["checks"] if c["id"] == "C2")["reason"]   # S2 still runs 1.0


# ---- adapter -----------------------------------------------------------------------------------------------
def test_modbus_adapter_reads_and_writes_by_name(env):
    from coldguard.adapters import ControllerAdapter, ModbusAdapter
    fleet, _, _ = env
    with ModbusAdapter(fleet.sites["H1"].urls["modbus"]) as dev:
        assert isinstance(dev, ControllerAdapter)
        assert dev.read_config(1)["setpoint_c"] == 4.0
        assert dev.read_live(1)["state"] in ("cooling", "defrost", "drip", "off")
        dev.write_param(1, "setpoint_c", 4.5)
        assert dev.read_config(1)["setpoint_c"] == 4.5
        with pytest.raises(ValueError):
            dev.write_param(1, "reported_air_c", 1.0)
