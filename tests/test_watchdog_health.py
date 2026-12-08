"""The watchdog counts as alive only after a poll that finished, and trusts only fresh sensor readings
(audit F6, Dec 9).

Before: `last_poll_wall` was stamped at the *start* of a poll, so a poll that crashed straight after still looked
fresh to the self-watchdog. One unreachable sensor service crashed the whole poll, for every site. And a sensor
reading was used whatever its timestamp, so a replayed or frozen reading was trusted as the truth.
"""

import math

import pytest

from coldguard import scenes
from coldguard import watchdog as wd
from coldguard.selfwatch import SelfWatch


@pytest.fixture
def env():
    with scenes.environment("wd-health") as e:
        yield e


def test_a_poll_that_fails_is_not_a_heartbeat(env, monkeypatch):
    dog = env.watchdog
    env.poll()
    ok_at = dog.last_poll_wall
    sw = SelfWatch(env.gw, env.worker, dog)
    assert sw._probe_watchdog() is None

    def broken(site):
        raise RuntimeError("graph read failed mid-poll")
    monkeypatch.setattr(dog, "_units", broken)
    with pytest.raises(RuntimeError):
        env.poll()
    assert dog.last_poll_wall == ok_at                       # only a finished poll counts
    why = sw._probe_watchdog()
    assert why and "last poll failed" in why and "RuntimeError" in why


def test_an_unreachable_sensor_service_is_reported_and_the_poll_still_finishes(env, monkeypatch):
    real, h1_sensors = wd.call, env.fleet.sites["H1"].urls["sensors"]

    def down(method, url, *a, **kw):                                 # H1's sensor service stops answering
        if url.startswith(h1_sensors):
            raise ConnectionRefusedError("sensor service unreachable")
        return real(method, url, *a, **kw)
    monkeypatch.setattr(wd, "call", down)
    before = env.watchdog.last_poll_wall
    events = env.poll()
    down = [e for e in events if e["site"] == "H1" and "sensor" in e["headline"] and e["verdict"] == "ESCALATE"]
    assert len(down) == 1, [e["headline"] for e in events]
    assert env.watchdog.last_poll_wall != before                   # the other sites and units were still checked
    again = env.poll()
    assert not [e for e in again if e["site"] == "H1" and "sensor" in e["headline"]]   # reported once, not every poll


@pytest.mark.parametrize("spoil, why", [
    (lambda r: {**r, "t": r["t"] - 3600}, "stale"),               # a replayed or frozen reading
    (lambda r: {k: v for k, v in r.items() if k != "t"}, "no time"),
    (lambda r: {**r, "air_c": math.nan}, "not a number"),
])
def test_a_stale_or_malformed_sensor_reading_is_not_trusted(env, monkeypatch, spoil, why):
    real = wd.call

    def sensors(method, url, *a, **kw):
        status, body = real(method, url, *a, **kw)
        if url.endswith("/sensors") and isinstance(body, dict):
            body = {sid: (spoil(r) if r.get("unit") == "U07" else r) for sid, r in body.items()}
        return status, body
    monkeypatch.setattr(wd, "call", sensors)
    events = env.poll(10)
    bad = [e for e in events if e["unit"] == "U07" and "sensor" in e["headline"]]
    assert len(bad) == 1 and bad[0]["verdict"] == "ESCALATE", [e["headline"] for e in events]
    assert why in bad[0]["headline"]
    rows = env.worker.call(lambda c: c.execute("MATCH (u:Unit {id: 'U07'}) RETURN u.temp_c AS t").fetchall())
    assert rows[0]["t"] is not None and not math.isnan(rows[0]["t"])   # the controller's own value was used
