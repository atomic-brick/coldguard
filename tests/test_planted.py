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


def test_watchdog_restores_alarm_notification_silenced_around_the_gateway():
    # P03 and P04 were missed around the gateway until the watchdog watched the supervisor too
    r = planted.run("P03", "bypass")
    assert r["outcome"] == "caught and reverted" and "notification" in r["watchdog"][0]["headline"], r
    r = planted.run("P04", "bypass")
    assert r["outcome"] == "caught, not reverted" and "stopped answering" in r["watchdog"][0]["headline"], r


def test_watchdog_keeps_an_approved_notification_change():
    from coldguard import scenes
    from coldguard.sim.emulator import call
    with scenes.environment("notify-approved") as env:
        url = env.gw.sites["H1"].urls["supervisor"]
        tok = {p: call("POST", url + "/api/login", {"user": p, "password": f"demo-{p.lower()}"})[1]["token"]
               for p in ("P3", "P4", "P5")}
        s, b = call("POST", url + "/api/notify", {"recipients": ["duty-phone", "lab-pager"]}, tok["P5"])
        assert b["verdict"] == "HOLD"
        for p in ("P3", "P4"):                                   # two approvers with independent paths
            s, r = call("POST", url + "/api/coldguard/approve", {"evaluation": b["evaluation"], "reason": "new pager"},
                        tok[p])
            assert s == 200, r
        assert r["complete"]
        assert not [e for e in env.poll(5) if "notification" in e["headline"]]       # approved: left alone
        assert env.fleet.sites["H1"].notify["recipients"] == ["duty-phone", "lab-pager"]
