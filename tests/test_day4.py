"""Day 4: fleet correlation, state, agents, approvals, the audit chain, the watchdog, fleet checks, aggregation,
and every scene end to end."""

import json
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from coldguard import audit, cli, graphio, scenes, store
from coldguard.decide import NotApproved, Proposal, approve, decide, record
from coldguard.sim.emulator import make_controller

THU = datetime(2026, 12, 10, 7, 30)
EKC, XR = "EKC 202 (emulated)", "XR60CX (emulated)"
EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
quiet = lambda *_: None  # noqa: E731


@pytest.fixture
def conn(tmp_path):
    c = graphio.connect(tmp_path / "store")
    graphio.load_seed(c, store.SEED.read_text(encoding="utf-8"))
    yield c
    c.close()


def cfg(kind="blood_fridge", model=EKC, sp=4.0):
    return make_controller({"unit_id": "x", "address": 1, "kind": kind, "model": model, "setpoint_c": sp}).cfg


def check(d, cid):
    return next(c for c in d.checks if c.id == cid)


# ---- C6 fleet correlation ---------------------------------------------------------------------------------
def test_identical_change_across_units_becomes_a_fleet_incident(conn):
    for i, unit in enumerate(["U01", "U02"]):
        d = decide(conn, Proposal("P1", "set_setpoint", "S1", unit, {"setpoint_c": 4.0}, THU + timedelta(minutes=i)),
                   current=cfg("chiller", XR, 3.0))
        record(conn, d, applied=True)
    d = decide(conn, Proposal("P1", "set_setpoint", "S1", "U03", {"setpoint_c": 4.0}, THU + timedelta(minutes=5)),
               current=cfg("chiller", XR, 4.0))
    assert check(d, "C6").outcome == "RED" and d.verdict == "BLOCK"
    record(conn, d, applied=False)
    inc = conn.execute("MATCH (:Change)-[:PART_OF]->(i:Incident) RETURN DISTINCT i.id AS id").fetchall()
    assert len(inc) == 1 and inc[0]["id"].startswith("INC-")


def test_fleet_window_expires(conn):
    for i, unit in enumerate(["U01", "U02"]):
        d = decide(conn, Proposal("P1", "set_setpoint", "S1", unit, {"setpoint_c": 4.0}, THU + timedelta(minutes=i)),
                   current=cfg("chiller", XR, 3.0))
        record(conn, d, applied=True)
    d = decide(conn, Proposal("P1", "set_setpoint", "S1", "U03", {"setpoint_c": 4.0}, THU + timedelta(minutes=45)),
               current=cfg("chiller", XR, 4.0))
    assert check(d, "C6").outcome == "GREEN"


# ---- C10 state ----------------------------------------------------------------------------------------------
def test_unit_in_safe_state_holds_changes(conn):
    conn.execute("MATCH (u:Unit {id: 'U07'}) SET u.state = 'safe'")
    d = decide(conn, Proposal("P3", "set_setpoint", "H1", "U07", {"setpoint_c": 4.5}, THU), current=cfg())
    assert check(d, "C10").outcome == "AMBER" and d.verdict == "HOLD"


# ---- C5 agents ------------------------------------------------------------------------------------------------
def test_agent_authority_is_a_path_through_its_human(conn):
    ok = decide(conn, Proposal("A1", "set_setpoint", "H1", "U07", {"setpoint_c": 4.5}, THU), current=cfg())
    assert check(ok, "C5").outcome == "GREEN" and "A1" in check(ok, "C5").paths[0]
    assert ok.verdict == "ALLOW"


def test_agent_cannot_use_an_operation_it_was_not_delegated(conn):
    d = decide(conn, Proposal("A1", "set_alarm_limits", "H1", "U07", {"alarm_delay_min": 120}, THU), current=cfg())
    assert d.verdict == "BLOCK" and "may not set_alarm_limits" in check(d, "C5").reason


def test_agent_delegation_expires(conn):
    d = decide(conn, Proposal("A1", "set_setpoint", "H1", "U07", {"setpoint_c": 4.5}, datetime(2027, 1, 5, 7, 30)),
               current=cfg())
    assert d.verdict == "BLOCK" and "expired" in check(d, "C5").reason


# ---- approvals --------------------------------------------------------------------------------------------------
def _held(conn):
    d = decide(conn, Proposal("P3", "set_setpoint", "H1", "U07", {"setpoint_c": 4.5}, datetime(2026, 12, 13, 2)),
               current=cfg())
    assert d.verdict == "HOLD"
    record(conn, d, applied=False)
    return d


def test_requester_and_agents_cannot_approve(conn):
    d = _held(conn)
    with pytest.raises(NotApproved, match="own authority path"):
        approve(conn, d, "P3", "mine", THU)
    with pytest.raises(NotApproved, match="no authority path"):
        approve(conn, d, "A1", "agent", THU)
    assert approve(conn, d, "P5", "checked", THU)["complete"]


def test_the_human_who_delegated_cannot_approve_the_agents_held_change(conn):
    d = decide(conn, Proposal("A1", "set_setpoint", "H1", "U07", {"setpoint_c": 4.5}, datetime(2026, 12, 13, 2)),
               current=cfg())
    assert d.verdict == "HOLD" and check(d, "C4").outcome == "AMBER"
    record(conn, d, applied=False)
    with pytest.raises(NotApproved, match="own authority path"):
        approve(conn, d, "P3", "my agent", THU)
    assert approve(conn, d, "P5", "checked", THU)["complete"]


def test_break_glass_needs_reason_and_independent_paths(conn):
    d = decide(conn, Proposal("P3", "set_setpoint", "H1", "U07", {"setpoint_c": 12.0}, THU), current=cfg())
    assert d.verdict == "BLOCK"
    record(conn, d, applied=False)
    with pytest.raises(NotApproved, match="reason"):
        approve(conn, d, "P5", " ", THU)
    first = approve(conn, d, "P5", "moved to BF-2", THU)
    assert first["needed"] == 2 and not first["complete"]
    with pytest.raises(NotApproved, match="already approved"):
        approve(conn, d, "P5", "again", THU)
    assert approve(conn, d, "P4", "moved to BF-2", THU)["complete"]


def test_raw_modbus_writes_can_never_be_break_glassed(conn):
    # Outside review, Dec 9: in a fleet that grants the debug tool, two approvers could push a raw register write
    # past its BLOCK, and the unit's contents check never ran. Grant it here, so authority isn't what refuses it.
    conn.execute("MATCH (:Role {name: 'contractor'})-[m:MAY_CHANGE]->(:Store {id: 'H1'}) "
                 "SET m.ops = m.ops + ['debug_modbus_tool']")
    conn.execute("MATCH (o:Operation {name: 'debug_modbus_tool'}), (cm:ControllerModel) MERGE (o)-[:ALLOWED_FOR]->(cm)")
    conn.commit()
    d = decide(conn, Proposal("P4", "debug_modbus_tool", "H1", None, {"unit": 7, "register": 0, "value": 200}, THU),
               current=None)
    assert d.verdict == "BLOCK" and check(d, "C5").outcome == "GREEN"
    record(conn, d, applied=False)
    for approver in ("P5", "P3"):
        with pytest.raises(NotApproved, match="raw Modbus tool"):
            approve(conn, d, approver, "urgent repair", THU)


# ---- audit chain ----------------------------------------------------------------------------------------------
@pytest.fixture
def chained(conn, tmp_path):
    chain = audit.Chain(tmp_path / "audit")
    for i in range(12):                                   # crosses one checkpoint (every 10)
        d = decide(conn, Proposal("P3", "set_setpoint", "H1", "U07", {"setpoint_c": 20.0 + i}, THU), current=cfg())
        record(conn, d, applied=False, audit=chain)
    return conn, chain


def test_audit_chain_verifies(chained):
    conn, chain = chained
    ok, msg = audit.verify(conn, chain.key0, chain.checkpoints)
    assert ok and "12 entries" in msg
    assert len(chain.checkpoints.read_text().splitlines()) == 1


def test_edited_entry_breaks_the_chain(chained):
    conn, chain = chained
    conn.execute("MATCH (e:Evaluation {seq: 4}) SET e.verdict = 'ALLOW'")
    ok, msg = audit.verify(conn, chain.key0, chain.checkpoints)
    assert not ok and "edited" in msg


def test_deleted_entry_breaks_the_chain(chained):
    conn, chain = chained
    conn.execute("MATCH (e:Evaluation {seq: 12}) DETACH DELETE e")
    ok, msg = audit.verify(conn, chain.key0, chain.checkpoints)
    assert ok                       # the tail is gone, but the checkpoint at 10 still holds ...
    conn.execute("MATCH (e:Evaluation) WHERE e.seq >= 10 DETACH DELETE e")
    ok, msg = audit.verify(conn, chain.key0, chain.checkpoints)
    assert not ok and "removed" in msg   # ... and once it is crossed, the removal shows
    conn.execute("MATCH (e:Evaluation {seq: 3}) DETACH DELETE e")
    ok, msg = audit.verify(conn, chain.key0, None)
    assert not ok and "gap" in msg


def test_a_stolen_current_key_cannot_rewrite_history(chained):
    conn, chain = chained
    import hashlib
    import hmac
    stolen = bytes.fromhex(json.loads((chain.dir / "audit_state.json").read_text())["key"])
    e = conn.execute("MATCH (e:Evaluation {seq: 2}) RETURN e.id AS id, e.status AS status, e.headline AS headline, "
                     "e.detail AS detail, e.at_iso AS at, e.prev_hash AS prev").fetchall()[0]
    forged = hmac.new(stolen, e["prev"].encode() + audit.canonical(audit.entry_record({**e, "verdict": "ALLOW"})),
                      hashlib.sha256).hexdigest()
    conn.execute("MATCH (e:Evaluation {seq: 2}) SET e.verdict = 'ALLOW', e.hash = $h", {"h": forged})
    assert not audit.verify(conn, chain.key0, chain.checkpoints)[0]


# ---- watchdog CUSUM (unit level) ----------------------------------------------------------------------------
def test_cusum_flags_slow_drift_once():
    from coldguard.watchdog import Watchdog
    dog = Watchdog.__new__(Watchdog)
    dog.cusum, dog.flagged, written = {}, set(), []
    dog._contents = lambda unit: {}
    dog._write = lambda *a, **k: written.append(a) or {"verdict": a[2]}
    for i in range(40):           # 1.5°C above the top of the band each poll
        dog._cusum("H1", "U07", 4.0 + 1.0 + 1.5 + 0.5, 4.0, 2.0, "cooling", THU)
    assert len(written) == 1 and written[0][2] == "ESCALATE"
    dog.cusum = {}
    for i in range(40):           # inside the band: nothing
        dog._cusum("H1", "U08", 5.0, 5.0, 2.0, "cooling", THU)
    assert len(written) == 1


# ---- C7 / C8 / C11 ----------------------------------------------------------------------------------------------
def _update(name):
    return json.loads((EXAMPLES / name).read_text(encoding="utf-8"))


def test_signed_update_that_harms_plasma_is_blocked(conn):
    from coldguard.fleetchecks import assess_update
    u = _update("update_defrost_2.1.json")
    u.update((u.pop("stages", None) or [{}])[0])
    r = assess_update(conn, u, at=THU)
    assert r["verdict"] == "BLOCK" and any(x["unit"] == "U09" and x["verdict"] == "BLOCK" for x in r["units"])


def test_staged_rollout_order(conn):
    from coldguard.fleetchecks import assess_update
    u = _update("update_firmware_2.2.json")
    got = []
    for stage in u.pop("stages"):
        got.append(assess_update(conn, {**u, **stage}, at=THU)["verdict"])
    assert got == ["BLOCK", "ALLOW", "ALLOW"]


def test_wrong_signer_is_blocked(conn):
    from coldguard.fleetchecks import assess_update
    u = _update("update_firmware_2.2.json")
    u.update(u.pop("stages")[1], signed_by="P4")
    r = assess_update(conn, u, at=THU, record=False)
    assert r["verdict"] == "BLOCK" and "does not work for" in r["headline"]


def test_triage_puts_the_bypassed_supervisor_first(conn):
    from coldguard.fleetchecks import triage
    order = [r["site"] for r in triage(conn)]
    assert order == ["S1", "S2", "H1"]


def test_policy_weakening_is_found(conn):
    from coldguard.fleetchecks import policy_check
    same = policy_check(conn, (EXAMPLES / "policy_current.cypher").read_text(encoding="utf-8"))
    assert same["verdict"] == "ALLOW" and not same["weakens"]
    weak = policy_check(conn, (EXAMPLES / "policy_weakened.cypher").read_text(encoding="utf-8"))
    assert weak["verdict"] == "HOLD" and len(weak["weakens"]) == 2


# ---- scenes end to end (real HTTP and Modbus on localhost) --------------------------------------------------
def test_scene_bypass_reverts_then_stops_fighting():
    r = scenes.bypass(quiet)
    assert r["verdicts"].count("REVERT") >= 2 and "ESCALATE" in r["verdicts"]
    assert r["state"] == "safe"


def test_scene_lying_controller_is_caught_by_the_sensor():
    assert "ESCALATE" in scenes.lying(quiet)["verdicts"]


def test_scene_approvals_break_glass_applies():
    r = scenes.approvals(quiet)
    assert r["device_setpoint"] == 12.0


def test_scene_demand_response_stays_inside_the_delegation_and_the_limits():
    r = scenes.demand_response(quiet)
    # S2 is in England, where chilled food may be kept up to 8 °C, so raising the milk from 3 to 5 °C is allowed
    assert r["steps"] == [("U10", "ALLOW"), ("U05", "ALLOW"), ("U06", "ALLOW"),
                          ("defrost U05", "BLOCK"), ("U10 at 17:30", "HOLD"), ("U10 after expiry", "BLOCK")]
    assert r["hidden"] == 0                    # the limits-only store has no people, roles or network routes


def test_scene_stores_verify_and_aggregate(tmp_path):
    scenes.attack(quiet)
    names = [p.name for p in cli._scene_stores()]
    assert {"attack", "bypass", "approvals", "demand-response"} <= set(names)
    assert cli.main(["verify-audit"]) == 0
    from coldguard.aggregate import aggregate
    dest = store.fresh_live(tmp_path / "agg")
    try:
        src = {n: store.RUNTIME / "scenes" / n for n in ("attack", "approvals")}
        first = aggregate(src, dest)
        again = aggregate(src, dest)          # idempotent
        n = dest.execute("MATCH (e:Evaluation) RETURN count(e) AS n, collect(DISTINCT e.source) AS s").fetchall()[0]
    finally:
        dest.close()
    assert first == again and set(n["s"]) == {"attack", "approvals"}
    assert n["n"] == first["nodes"] - _non_eval_nodes(src)


def _non_eval_nodes(src):
    total = 0
    for p in src.values():
        c = graphio.connect(p, read_only=True)
        try:
            total += c.execute("MATCH (n) WHERE n:Change OR n:Approval OR n:Incident OR n:Update "
                               "RETURN count(n) AS n").fetchall()[0]["n"]
        finally:
            c.close()
    return total


def test_why_explains_unit_7(capsys):
    scenes.attack(quiet)
    assert cli.main(["why", "U07", "--store", str(store.RUNTIME / "scenes" / "attack")]) == 0
    out = capsys.readouterr().out
    assert "BLOCK" in out and "edqm_rbc" in out and "allowed setpoint today: 3..5°C" in out


# ---- compressor restart delay (our own 5-min floor) -------------------------------------------------------
def test_lowering_the_restart_delay_is_refused(conn):
    d = decide(conn, Proposal("P3", "set_setpoint", "H1", "U07", {"comp_min_off_min": 0}, THU), current=cfg())
    assert d.verdict == "BLOCK" and "restart delay" in check(d, "R2").reason


def test_watchdog_keeps_the_restart_delay_on():
    from coldguard.decide import RESTART_DELAY_MIN
    from coldguard.protocols.registers import BY_NAME
    from coldguard.sim.emulator import call
    with scenes.environment("restart-delay") as env:
        fleet, gw, worker = env
        units = [c for site in fleet.sites.values() for c in site.units.values()]
        assert all(c.cfg.comp_min_off_min >= RESTART_DELAY_MIN for c in units)
        sup = fleet.sites["S2"].urls["supervisor"]
        token = call("POST", sup + "/api/login", {"user": "admin", "password": "S3cure-S2"})[1]["token"]
        call("POST", sup + "/api/units/U05/params", {"comp_min_off_min": 0}, token)    # around the gateway
        assert fleet.sites["S2"].units["U05"].cfg.comp_min_off_min == 0
        events = [e for e in env.poll(5) if e["unit"] == "U05"]
        assert [e["verdict"] for e in events][:1] == ["REVERT"]
        assert fleet.sites["S2"].units["U05"].cfg.comp_min_off_min == RESTART_DELAY_MIN
        assert BY_NAME["comp_min_off_min"].address == 8


# ---- each check on its own (found by mutation testing: these faults were masked by another failing check) ---------
def test_a_role_without_the_operation_has_no_authority_path(conn):
    d = decide(conn, Proposal("P1", "set_alarm_limits", "S1", "U01", {"alarm_delay_min": 30}, THU),
               current=cfg("chiller", XR, 3.0))
    assert check(d, "C5").outcome == "RED"


def test_an_agent_is_held_to_its_own_narrower_operation_list(conn):
    conn.execute("""MATCH (p:Person {id: 'P1'})
                    CREATE (:Agent {id: 'X1', name: 'test service'})-[:ACTS_FOR {until: date('2026-12-31'),
                           ops: ['set_setpoint']}]->(p)""")
    d = decide(conn, Proposal("X1", "start_defrost", "S1", "U01", {}, THU), current=cfg("chiller", XR, 3.0))
    assert check(d, "C5").outcome == "RED" and "may not start_defrost" in check(d, "C5").reason


def test_a_forbidden_state_transition_is_red(conn):
    conn.execute("MATCH (u:Unit {id: 'U01'}) SET u.state = 'off'")
    d = decide(conn, Proposal("P1", "start_defrost", "S1", "U01", {}, THU), current=cfg("chiller", XR, 3.0))
    assert check(d, "C10").outcome == "RED" and d.verdict == "BLOCK"


def test_clearing_history_is_red_even_for_someone_allowed_to_ask(conn):
    conn.execute("""MATCH (:Role {name: 'contractor'})-[m:MAY_CHANGE]->(:Store {id: 'S1'})
                    SET m.ops = m.ops + ['clear_history']""")
    d = decide(conn, Proposal("P4", "clear_history", "S1", None, {}, THU), current=None)
    assert check(d, "C5").outcome == "GREEN"
    assert any(c.id == "R2" and c.outcome == "RED" and "history" in c.reason for c in d.checks)
    assert d.verdict == "BLOCK"


# ---- boundaries and scoping (found by mutation testing) ------------------------------------------------------------
def test_repeating_a_change_on_the_same_unit_is_not_a_fleet_pattern(conn):
    for i, unit in enumerate(["U01", "U02"]):
        d = decide(conn, Proposal("P1", "set_setpoint", "S1", unit, {"setpoint_c": 4.0}, THU + timedelta(minutes=i)),
                   current=cfg("chiller", XR, 3.0))
        record(conn, d, applied=True)
    d = decide(conn, Proposal("P1", "set_setpoint", "S1", "U01", {"setpoint_c": 4.0}, THU + timedelta(minutes=5)),
               current=cfg("chiller", XR, 4.0))
    assert check(d, "C6").outcome == "GREEN"        # one other unit, not two: U01 itself doesn't count


def test_the_allow_list_is_per_controller_model(conn):
    # both case-controller models allow the same operations in the seed, so take one away from XR60CX only
    conn.execute("MATCH (:Operation {name: 'start_defrost'})-[a:ALLOWED_FOR]->(:ControllerModel {name: $m}) DELETE a",
                 {"m": XR})
    d = decide(conn, Proposal("P1", "start_defrost", "S1", "U01", {}, THU), current=cfg("chiller", XR, 3.0))
    assert d.verdict == "BLOCK" and "not allowed for " + XR in d.checks[0].reason


def test_restart_delay_one_minute_under_the_floor_is_refused(conn):
    d = decide(conn, Proposal("P4", "set_defrost_termination", "S1", "U01", {"comp_min_off_min": 4}, THU),
               current=cfg("chiller", XR, 3.0))
    assert any(c.id == "R2" and c.outcome == "RED" and "restart delay" in c.reason for c in d.checks)


def test_the_maintenance_window_ends_at_its_end_minute(conn):
    d = decide(conn, Proposal("P3", "set_setpoint", "H1", "U07", {"setpoint_c": 4.5}, datetime(2026, 12, 10, 9, 0)),
               current=cfg())
    assert check(d, "C4").outcome == "AMBER"


def test_minimum_time_in_a_state_is_enforced_in_full(conn):
    conn.execute("MATCH (:State {name: 'cooling'})-[r:CAN_GO_TO]->(:State {name: 'defrost'}) SET r.min_interval_min = 30")
    conn.execute("MATCH (u:Unit {id: 'U01'}) SET u.state = 'cooling', u.state_since = datetime($t)",
                 {"t": (THU - timedelta(minutes=20)).isoformat()})
    d = decide(conn, Proposal("P1", "start_defrost", "S1", "U01", {}, THU), current=cfg("chiller", XR, 3.0))
    assert check(d, "C10").outcome == "AMBER"       # 20 of 30 minutes: not long enough


def test_a_delegation_ends_on_its_expiry_date(conn):
    d = decide(conn, Proposal("A1", "set_setpoint", "H1", "U07", {"setpoint_c": 4.5}, datetime(2027, 1, 1, 7, 30)),
               current=cfg())
    assert check(d, "C5").outcome == "RED"


def test_raising_the_high_alarm_by_half_a_degree_is_weakening(conn):
    d = decide(conn, Proposal("P4", "set_alarm_limits", "S1", "U01", {"alarm_high_c": 8.5}, THU),
               current=cfg("chiller", XR, 3.0))
    assert check(d, "AI").outcome == "RED", check(d, "AI").reason


def test_delegations_do_not_chain(conn):
    conn.execute("""MATCH (p:Person {id: 'P6'})
                    CREATE (:Agent {id: 'X2', name: 'test service'})-[:ACTS_FOR {until: date('2026-12-31'),
                           ops: ['set_setpoint']}]->(p)""")
    d = decide(conn, Proposal("X2", "set_setpoint", "S1", "U01", {"setpoint_c": 4.0}, THU),
               current=cfg("chiller", XR, 3.0))
    assert check(d, "C5").outcome == "RED"          # agent -> P6 -> P1 is two hops; one is the limit


# ---- firmware through the gateway must have passed the update gate (outside review, Dec 9) -------------------
def _gate_passed(conn, version, site, stage="canary"):
    from coldguard.decide import Q_SITE_MODEL
    model = conn.execute(Q_SITE_MODEL, {"site": site}).fetchall()[0]["model"]
    conn.execute("MATCH (cm:ControllerModel {name: $m}), (st:Store {id: $s}) "
                 "CREATE (up:Update {id: 'UP-TEST', version: $v})-[:TARGETS]->(cm), "
                 "(up)-[:ROLLED_OUT_TO {stage: $stage}]->(st)", {"m": model, "s": site, "v": version, "stage": stage})
    conn.commit()


def test_firmware_that_skipped_the_update_gate_is_blocked_for_good(conn):
    d = decide(conn, Proposal("P4", "firmware_update", "S1", None, {"version": "5.3"}, THU), current=None)
    assert d.verdict == "BLOCK" and check(d, "C7").outcome == "RED" and check(d, "C5").outcome == "GREEN"
    record(conn, d, applied=False)
    with pytest.raises(NotApproved, match="update gate"):
        approve(conn, d, "P5", "vendor said it's fine", THU)


def test_firmware_the_gate_passed_for_this_store_goes_to_two_approvers(conn):
    _gate_passed(conn, "5.3", "S1")
    d = decide(conn, Proposal("P4", "firmware_update", "S1", None, {"version": "5.3"}, THU), current=None)
    c7 = check(d, "C7")
    assert c7.outcome == "GREEN" and c7.paths == [["UP-TEST", "S1"]]
    assert d.verdict == "HOLD" and any("two approvers" in c.reason for c in d.checks)


def test_firmware_passed_for_another_store_or_version_is_blocked(conn):
    _gate_passed(conn, "5.3", "S1")
    other_store = decide(conn, Proposal("P4", "firmware_update", "S2", None, {"version": "5.3"}, THU), current=None)
    other_version = decide(conn, Proposal("P4", "firmware_update", "S1", None, {"version": "5.4"}, THU), current=None)
    assert check(other_store, "C7").outcome == "RED" and other_store.verdict == "BLOCK"
    assert check(other_version, "C7").outcome == "RED" and other_version.verdict == "BLOCK"
