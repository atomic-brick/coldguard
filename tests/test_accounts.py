"""Gateway accounts: hashed passwords, lockout, token expiry, suspension of probing accounts, withheld evidence."""

from datetime import datetime

from coldguard import accounts as acc
from coldguard import scenes
from coldguard.sim.emulator import call


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def test_passwords_are_kept_only_as_salted_hashes():
    a = acc.Accounts({"P1": "demo-p1", "P2": "demo-p1"})
    stored = repr(a._hashed)
    assert "demo-p1" not in stored and a._hashed["P1"] != a._hashed["P2"]      # same password, different salt
    assert a.check("P1", "demo-p1") is None and a.check("P1", "wrong") == "bad credentials"
    assert a.check("nobody", "demo-p1") == "bad credentials" and a.check("P1", "") == "bad credentials"


def test_repeated_failures_lock_the_account_for_a_while():
    clock = Clock()
    a = acc.Accounts({"P1": "demo-p1"}, now=clock)
    for _ in range(acc.MAX_FAILURES):
        a.check("P1", "guess")
    assert "locked" in a.check("P1", "demo-p1")                 # even the right password, while locked
    clock.t += acc.LOCKOUT_S + 1
    assert a.check("P1", "demo-p1") is None


def test_probing_suspends_only_after_enough_blocks_close_together():
    a = acc.Accounts({})
    t = datetime(2026, 12, 10, 7, 30)
    assert not a.note("P4", "BLOCK", t) and not a.note("P4", "ALLOW", t)
    assert not a.note("P4", "BLOCK", t.replace(minute=50))     # 20 min later: the first one has aged out
    assert not a.note("P4", "BLOCK", t.replace(minute=52))
    assert a.note("P4", "BLOCK", t.replace(minute=55)) and "P4" in a.suspended
    a.clear("P4")
    assert "P4" not in a.suspended


def test_tokens_expire():
    with scenes.environment("accounts-token") as env:
        h1 = env.gw.sites["H1"]
        clock = Clock()
        h1.accounts.now = clock
        token = h1.login("P3", "demo-p3")
        assert h1.person_for(token) == "P3"
        clock.t += acc.TOKEN_TTL_S + 1
        assert h1.person_for(token) is None


def test_a_probing_account_is_suspended_until_someone_else_clears_it():
    with scenes.environment("accounts-probe") as env:
        h1 = env.gw.sites["H1"]
        url = h1.urls["supervisor"]
        p4 = call("POST", url + "/api/login", {"user": "P4", "password": "demo-p4"})[1]["token"]
        for sp in (20.0, 12.0, 9.0):                             # walking down towards the edge
            s, b = call("POST", url + "/api/units/U07/params", {"setpoint_c": sp}, p4)
            assert (s, b["verdict"]) == (403, "BLOCK")
        s, b = call("POST", url + "/api/units/U07/params", {"setpoint_c": 4.5}, p4)
        assert s == 403 and b["code"] == "SUSPENDED"            # even a harmless change, until cleared
        inc = env.worker.call(lambda c: c.execute(
            "MATCH (i:Incident {kind: 'probing', person: 'P4'}) RETURN i.site AS site").fetchall())
        assert [r["site"] for r in inc] == ["H1"]
        s, b = call("POST", url + "/api/coldguard/unsuspend", {"person": "P4"}, p4)
        assert s == 403 and b["code"] == "SUSPENDED"             # not by the suspended person
        p5 = call("POST", url + "/api/login", {"user": "P5", "password": "demo-p5"})[1]["token"]
        s, b = call("POST", url + "/api/coldguard/unsuspend", {"person": "P4"}, p5)
        assert s == 200 and b["cleared"] == "P4"
        assert call("POST", url + "/api/units/U07/params", {"setpoint_c": 4.5}, p4)[0] == 401   # old session ended
        p4 = call("POST", url + "/api/login", {"user": "P4", "password": "demo-p4"})[1]["token"]
        s, b = call("POST", url + "/api/units/U07/params", {"setpoint_c": 4.5}, p4)
        assert b["verdict"] == "ALLOW"


def test_a_caller_without_authority_learns_the_verdict_but_not_the_contents():
    with scenes.environment("accounts-withheld") as env:
        url = env.gw.sites["H1"].urls["supervisor"]
        p5 = call("POST", url + "/api/login", {"user": "P5", "password": "demo-p5"})[1]["token"]   # no set_setpoint
        s, b = call("POST", url + "/api/units/U07/params", {"setpoint_c": 20.0}, p5)
        assert s == 403 and b["verdict"] == "BLOCK" and b["headline"].startswith("C5")
        assert b["allowed"] == {} and b["time_to_harm"] == [] and "withheld" in b
        assert "Red cell" not in str(b) and "B17" not in str(b)
        p3 = call("POST", url + "/api/login", {"user": "P3", "password": "demo-p3"})[1]["token"]   # has authority
        s, b = call("POST", url + "/api/units/U07/params", {"setpoint_c": 20.0}, p3)
        assert "Red cell" in str(b) and b["allowed"]["setpoint_c"]
