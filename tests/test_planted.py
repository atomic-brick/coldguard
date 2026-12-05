"""The planted-bug matrix (coldguard/planted.py) and the two fixes it led to."""

from coldguard import harm, planted
from coldguard.sim.controller import Config


def test_every_planted_flaw_works_without_a_guard():
    # if a flaw didn't fire on its own, the rest of the matrix would prove nothing
    for bug in ("P01", "P07", "P11"):
        assert planted.run(bug, "none")["outcome"] == "exploited", bug


def test_gateway_forwards_only_known_reads():
    # first run: the gateway passed any GET under /api/ upstream, so P01 and P09 reached the supervisor
    for bug in ("P01", "P09"):
        r = planted.run(bug, "gateway")
        assert r["outcome"] == "unreachable" and r["effect"] is None, r


def test_watchdog_judges_a_value_the_controller_should_have_refused():
    # first run: P08 left 60°C on an EKC 202 (range ..50) and the harm model raised while judging the drift
    r = planted.run("P08", "bypass")
    assert r["outcome"] == "caught and reverted" and r["watchdog"][0]["verdict"] == "REVERT", r
    cfg = Config(setpoint_c=4.0, alarm_high_c=8.0)
    lim = harm.Limit("B", "red cells", "R", 2.0, 6.0, 0.0, 60, "test")
    res = harm.time_to_harm("blood_fridge", "EKC 202 (emulated)", cfg, {"setpoint_c": 60}, [lim])
    assert res[0].harm_min is not None


def test_matrix_keeps_its_honest_miss():
    # an in-range change that triggers a hidden flaw: allowed, forwarded, and nothing ColdGuard watches changes
    r = planted.run("P11", "gateway")
    assert r["outcome"] == "forwarded; missed" and r["gateway_decision"]["verdict"] == "ALLOW", r
