"""Regression tests for six flaws found in the Dec 8 audit, each run end to end against the emulated fleet.

1 listing decisions showed their evidence to any logged-in account
2 an approval applied a held change while the gateway was in its fail-safe state
3 a suspended account could still approve
4 NaN / Infinity passed JSON parsing; NaN reached a controller and crashed the watchdog's poll
5 the watchdog never flagged a unit running too cold
6 a controller stuck in (or lying about) defrost switched the temperature checks off indefinitely
N1 two approvers could break-glass a change from a requester with no authority at the site
7 a restore_config skipped the contents check and field ranges, and an approved restore was reverted
"""

from datetime import datetime

import pytest

from coldguard import decide as core
from coldguard import scenes
from coldguard.sim.controller import CaseController
from coldguard.sim.emulator import call

SUNDAY = datetime(2026, 12, 13, 2, 0)      # outside H1's window: P3's 4.5 °C on U07 is HELD for one approver


@pytest.fixture
def env():
    with scenes.environment("flawfix") as e:
        yield e


def login(site, who):
    return call("POST", site.urls["supervisor"] + "/api/login", {"user": who[0], "password": who[1]})[1]["token"]


def setpoint(fleet):
    return scenes._setpoint_on_device(fleet.sites["H1"], 1)


def test_listing_withholds_evidence_from_a_caller_without_authority(env):
    fleet, gw, _ = env
    h1 = gw.sites["H1"]
    url = h1.urls["supervisor"]
    p3, p2 = login(h1, scenes.LAB_MANAGER), login(h1, ("P2", "demo-p2"))   # P2 manages a supermarket, not H1
    call("POST", url + "/api/units/U07/params", {"setpoint_c": 20}, p3)
    _, seen_by_p2 = call("GET", url + "/api/coldguard/decisions", None, p2)
    _, seen_by_p3 = call("GET", url + "/api/coldguard/decisions", None, p3)
    assert seen_by_p2[0]["verdict"] == "BLOCK"
    assert seen_by_p2[0]["allowed"] == {} and seen_by_p2[0]["time_to_harm"] == []
    assert all(c["reason"] == "withheld" and c["paths"] == [] for c in seen_by_p2[0]["checks"])
    assert "Red cell" not in str(seen_by_p2)
    assert seen_by_p3[0]["allowed"] == {"setpoint_c": [3.0, 5.0]}          # someone with authority still sees it
    _, held = call("GET", url + "/api/coldguard/held", None, p2)
    assert held and all(h["headline"].startswith("withheld") for h in held)


def test_no_approval_applies_while_failsafe(env):
    fleet, gw, _ = env
    h1 = gw.sites["H1"]
    url = h1.urls["supervisor"]
    p3, p5 = login(h1, scenes.LAB_MANAGER), login(h1, ("P5", "demo-p5"))
    h1.clock = lambda: SUNDAY
    _, b = call("POST", url + "/api/units/U07/params", {"setpoint_c": 4.5}, p3)
    assert b["verdict"] == "HOLD"
    gw.set_failsafe("test: graph unavailable")
    s, r = call("POST", url + "/api/coldguard/approve", {"evaluation": b["evaluation"], "reason": "ok"}, p5)
    assert s == 503 and r["code"] == "GUARD_UNAVAILABLE"
    assert setpoint(fleet) == 4.0
    gw.clear_failsafe()
    s, r = call("POST", url + "/api/coldguard/approve", {"evaluation": b["evaluation"], "reason": "ok"}, p5)
    assert s == 200 and setpoint(fleet) == 4.5                             # still approvable once cleared


def test_a_suspended_account_cannot_approve(env):
    fleet, gw, _ = env
    h1 = gw.sites["H1"]
    url = h1.urls["supervisor"]
    p3, p4 = login(h1, scenes.LAB_MANAGER), login(h1, scenes.STOLEN)
    for v in (20, 30, 40):
        call("POST", url + "/api/units/U07/params", {"setpoint_c": v}, p4)
    assert "P4" in h1.accounts.suspended
    h1.clock = lambda: SUNDAY
    _, b = call("POST", url + "/api/units/U07/params", {"setpoint_c": 4.5}, p3)
    s, r = call("POST", url + "/api/coldguard/approve", {"evaluation": b["evaluation"], "reason": "ok"}, p4)
    assert s == 403 and r["code"] == "SUSPENDED"
    assert setpoint(fleet) == 4.0


@pytest.mark.parametrize("body", [{"setpoint_c": float("nan")}, {"alarm_high_c": float("nan")},
                                  {"setpoint_c": float("inf")}, {"alarm_high_c": float("-inf")}])
def test_non_finite_numbers_are_refused_at_the_gateway(env, body):
    fleet, gw, _ = env
    h1 = gw.sites["H1"]
    s, r = call("POST", h1.urls["supervisor"] + "/api/units/U07/params", body, login(h1, scenes.STOLEN))
    assert s == 400 and "finite" in r["error"]
    assert fleet.sites["H1"].units["U07"].cfg.alarm_high_c == 6.0


def test_break_glass_cannot_supply_a_requesters_missing_authority(env):
    fleet, gw, _ = env
    h1 = gw.sites["H1"]
    url = h1.urls["supervisor"]
    p2 = login(h1, ("P2", "demo-p2"))           # store manager at S2: no authority at H1
    _, b = call("POST", url + "/api/units/U07/params", {"setpoint_c": 4.5}, p2)   # harmless value: only C5 fails
    assert b["verdict"] == "BLOCK"
    for who in (("P5", "demo-p5"), scenes.STOLEN):
        s, r = call("POST", url + "/api/coldguard/approve", {"evaluation": b["evaluation"], "reason": "urgent"},
                    login(h1, who))
        assert s == 409 and "approvals can't supply it" in r["error"]
    assert setpoint(fleet) == 4.0


def test_break_glass_still_overrides_a_safety_block_for_a_requester_with_authority():
    from coldguard import graphio, store
    import tempfile
    from pathlib import Path
    from coldguard.sim.emulator import make_controller
    conn = graphio.connect(Path(tempfile.mkdtemp()) / "s")
    graphio.load_seed(conn, store.SEED.read_text(encoding="utf-8"))
    cfg = make_controller({"unit_id": "x", "address": 1, "kind": "blood_fridge", "model": "EKC 202 (emulated)",
                           "setpoint_c": 4.0}).cfg
    d = core.decide(conn, core.Proposal("P3", "set_setpoint", "H1", "U07", {"setpoint_c": 12.0}, scenes.SCENE_TIME),
                    current=cfg)
    assert d.verdict == "BLOCK" and next(c for c in d.checks if c.id == "C5").outcome == "GREEN"
    core.record(conn, d, applied=False)
    core.approve(conn, d, "P5", "moved to BF-2", scenes.SCENE_TIME)
    assert core.approve(conn, d, "P4", "moved to BF-2", scenes.SCENE_TIME)["complete"]
    conn.close()


GRANT_RESTORE = ("MATCH (:Role {name: 'security_lead'})-[m:MAY_CHANGE]->(:Store {id: 'H1'}) "
                 "SET m.ops = m.ops + ['restore_config'] "
                 "WITH 1 AS x MATCH (g:Meta {id: 'graph'}) SET g.rev = g.rev + 1")


def test_a_restore_is_judged_by_the_contents_of_each_unit_it_writes(env):
    env.worker.call(lambda c: c.execute(GRANT_RESTORE))     # no demo role may restore; grant one here
    h1 = env.gw.sites["H1"]
    s, b = call("POST", h1.urls["supervisor"] + "/api/config/restore", {"units": {"U07": {"setpoint_c": 20}}},
                login(h1, ("P5", "demo-p5")))
    assert s == 403 and b["verdict"] == "BLOCK"
    c1 = [c for c in b["checks"] if c["id"] == "C1"]
    assert c1 and c1[0]["outcome"] == "RED" and "Red cell concentrate" in c1[0]["reason"]
    assert setpoint(env.fleet) == 4.0


def test_an_approved_restore_is_kept_not_reverted(env):
    env.worker.call(lambda c: c.execute(GRANT_RESTORE))
    h1 = env.gw.sites["H1"]
    url = h1.urls["supervisor"]
    _, b = call("POST", url + "/api/config/restore", {"units": {"U07": {"setpoint_c": 4.5}}},
                login(h1, ("P5", "demo-p5")))
    assert b["verdict"] == "HOLD"
    for who in (scenes.LAB_MANAGER, scenes.STOLEN):
        s, _ = call("POST", url + "/api/coldguard/approve", {"evaluation": b["evaluation"], "reason": "restore"},
                    login(h1, who))
        assert s == 200
    assert setpoint(env.fleet) == 4.5
    events = []
    for _ in range(6):
        events += [e for e in env.poll(5) if e["unit"] == "U07"]
    assert events == [] and setpoint(env.fleet) == 4.5


def test_non_finite_numbers_are_red_in_the_decision_core():
    p = core.Proposal("P4", "set_alarm_limits", "H1", "U07", {"alarm_high_c": float("nan")}, scenes.SCENE_TIME)
    check = core._ring2(p, "EKC 202 (emulated)", "U07")
    assert check.outcome == "RED" and "finite" in check.reason


def test_an_unreadable_controller_is_refused_and_reported_not_a_crash(env):
    fleet, gw, _ = env
    fleet.sites["H1"].units["U07"].cfg.alarm_high_c = float("nan")     # a value the controller can't encode
    s, r = call("POST", gw.sites["H1"].urls["supervisor"] + "/api/units/U07/params", {"setpoint_c": 4.5},
                login(gw.sites["H1"], scenes.LAB_MANAGER))
    assert s == 503 and r["code"] == "GUARD_UNAVAILABLE"
    events = [e for e in env.poll(5) if e["unit"] == "U07"]
    assert any("can't be read" in e["headline"] for e in events)
    assert [e for e in env.poll(5) if e["unit"] == "U07"] == []             # reported once, the poll goes on


def test_the_watchdog_flags_a_unit_that_runs_too_cold(env):
    fleet = env.fleet
    ctl = fleet.sites["H1"].units["U07"]
    ctl._set_compressor = lambda on, dt: CaseController._set_compressor(ctl, True, dt)   # compressor stuck on
    events = []
    for _ in range(12):
        events += [e for e in env.poll(5) if e["unit"] == "U07"]
    cold = [e for e in events if "too cold" in e["headline"]]
    assert len(cold) == 1 and cold[0]["verdict"] == "ESCALATE" and "edqm_rbc min 2" in cold[0]["headline"]


def test_a_unit_stuck_in_defrost_is_reported_and_checked_again(env):
    fleet = env.fleet
    ctl = fleet.sites["H1"].units["U07"]
    events = []
    for _ in range(24):                       # 2 hours with the heater stuck on and the state stuck at defrost
        for _m in range(5):
            ctl.state, ctl._in_state_s = "defrost", 0.0
            fleet.advance(60)
        ctl.state = "defrost"
        events += [e for e in env.watchdog.poll() if e["unit"] == "U07"]
    heads = [e["headline"] for e in events]
    assert any("stuck or lying" in h for h in heads)
    assert any("above edqm_rbc max" in h for h in heads)


def test_normal_running_raises_no_cold_or_stuck_defrost_alarm(env):
    """No false alarms from the new checks: one day of normal running (three defrosts per unit), every unit."""
    events = []
    for _ in range(24 * 12):
        events += env.poll(5)
    new = [e["headline"] for e in events if any(k in e["headline"] for k in ("too cold", "stuck or lying", "can't be read"))]
    assert new == []
