"""Sessions end with a suspension, and reads need a reason to be at the site (audit F2, F3, Dec 9).

F2  A suspended account kept its sessions: its token still read every supervisor endpoint, and once someone
    lifted the suspension the same token (possibly a stolen one) could write again. It could also log in again
    while suspended.
F3  Any logged-in account could read any site through that site's gateway: P2 (a supermarket manager) could
    read the hospital's units, history, events, alarm-notification settings and users.
"""

from coldguard import scenes
from coldguard.sim.emulator import call

READ_PATHS = ["/api/units", "/api/units/U07", "/api/history", "/api/events", "/api/notify", "/api/users"]


def _login(url, user, password):
    return call("POST", url + "/api/login", {"user": user, "password": password})


def _token(url, user, password):
    s, b = _login(url, user, password)
    assert s == 200, b
    return b["token"]


def _probe_until_suspended(url, token):
    for sp in (20.0, 12.0, 9.0):
        s, b = call("POST", url + "/api/units/U07/params", {"setpoint_c": sp}, token)
        assert (s, b.get("verdict")) == (403, "BLOCK")


def test_a_suspended_account_can_neither_read_nor_log_in():
    with scenes.environment("sessions-suspended") as env:
        h1 = env.gw.sites["H1"]
        url = h1.urls["supervisor"]
        p4 = _token(url, "P4", "demo-p4")
        assert call("GET", url + "/api/units", token=p4)[0] == 200            # P4 works at H1: may read
        _probe_until_suspended(url, p4)
        assert "P4" in h1.accounts.suspended
        for path in READ_PATHS:
            s, b = call("GET", url + path, token=p4)
            assert (s, b.get("code")) == (403, "SUSPENDED"), path
        s, b = _login(url, "P4", "demo-p4")
        assert s == 403 and "suspended" in b["error"]


def test_a_suspension_ends_sessions_at_every_site():
    with scenes.environment("sessions-fleet") as env:
        h1, s1 = env.gw.sites["H1"], env.gw.sites["S1"]
        p4_s1 = _token(s1.urls["supervisor"], "P4", "demo-p4")                 # the contractor works at S1 too
        _probe_until_suspended(h1.urls["supervisor"], _token(h1.urls["supervisor"], "P4", "demo-p4"))
        s, b = call("GET", s1.urls["supervisor"] + "/api/units", token=p4_s1)
        assert (s, b.get("code")) == (403, "SUSPENDED")


def test_lifting_a_suspension_does_not_revive_the_old_sessions():
    with scenes.environment("sessions-lifted") as env:
        h1 = env.gw.sites["H1"]
        url = h1.urls["supervisor"]
        p4 = _token(url, "P4", "demo-p4")                                      # perhaps the stolen one
        _probe_until_suspended(url, p4)
        p5 = _token(url, "P5", "demo-p5")
        s, b = call("POST", url + "/api/coldguard/unsuspend", {"person": "P4"}, p5)
        assert s == 200 and b["cleared"] == "P4"
        assert call("GET", url + "/api/units", token=p4)[0] == 401              # the old token stays dead
        s, b = call("POST", url + "/api/units/U07/params", {"setpoint_c": 4.5}, p4)
        assert s == 401 and "verdict" not in b
        fresh = _token(url, "P4", "demo-p4")                                    # the owner logs in again
        s, b = call("POST", url + "/api/units/U07/params", {"setpoint_c": 4.5}, fresh)
        assert b["verdict"] == "ALLOW"


def test_reads_need_an_authority_path_at_the_site():
    with scenes.environment("sessions-reads") as env:
        url = env.gw.sites["H1"].urls["supervisor"]
        p2 = _token(url, "P2", "demo-p2")              # manages Supermarket B; nothing to do with the blood bank
        p3 = _token(url, "P3", "demo-p3")              # the lab manager
        for path in READ_PATHS:
            s, b = call("GET", url + path, token=p2)
            assert s == 403 and "H1" in b["error"] and b.get("code") == "REFUSED", (path, s, b)
            assert "U07" not in str(b) or path == "/api/units/U07", (path, b)
            assert call("GET", url + path, token=p3)[0] == 200, path
        assert call("GET", url + "/api/units/U99", token=p2)[0] == 404           # unknown reads stay unknown
