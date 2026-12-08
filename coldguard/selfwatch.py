"""Who watches the watchdog: ColdGuard's own heartbeat. It beats only when every part of
the system has shown it is working, never from a timer loop alone.

`SelfWatch.check_once()` runs every probe:
  graph     the graph worker answers a trivial query within PROBE_TIMEOUT_S
  gateways  every site gateway answers GET /api/coldguard/health
  watchdog  the bypass watchdog has finished a poll within WATCHDOG_STALE_S, and its last one didn't fail
Only when all pass does it beat. If no beat lands for HEARTBEAT_TIMEOUT_S, every gateway fails closed: nothing
is judged or applied, and the controllers keep their last approved settings (their own alarms still work).
It does not clear itself: a person checks what failed and calls `clear()`.
"""

from __future__ import annotations

import json
import threading
import time
import urllib.request

PROBE_TIMEOUT_S = 2.0
WATCHDOG_STALE_S = 900.0          # 3 missed 5-minute polls
HEARTBEAT_TIMEOUT_S = 30.0


class SelfWatch:
    def __init__(self, gateway, worker, watchdog=None, *, timeout_s: float = HEARTBEAT_TIMEOUT_S,
                 watchdog_stale_s: float = WATCHDOG_STALE_S, clock=time.monotonic):
        self.gateway, self.worker, self.watchdog = gateway, worker, watchdog
        self.timeout_s, self.watchdog_stale_s, self.clock = timeout_s, watchdog_stale_s, clock
        self.last_beat = clock()
        self.failures: list[str] = []
        self.tripped: str | None = None
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    # ---- probes -----------------------------------------------------------------------------------------
    def _probe_graph(self) -> str | None:
        try:
            self.worker.call(lambda c: c.execute("RETURN 1 AS ok").fetchall(), timeout=PROBE_TIMEOUT_S)
        except Exception as e:
            return f"graph: {type(e).__name__}"
        return None

    def _probe_gateways(self) -> list[str]:
        bad = []
        for sid, g in self.gateway.sites.items():
            try:
                with urllib.request.urlopen(g.urls["supervisor"] + "/api/coldguard/health", timeout=PROBE_TIMEOUT_S) as r:
                    json.loads(r.read())
            except Exception as e:
                bad.append(f"gateway {sid}: {type(e).__name__}")
        return bad

    def _probe_watchdog(self) -> str | None:
        if self.watchdog is None:
            return None
        if self.watchdog.last_poll_error:            # a poll that started but didn't finish is no sign of life
            return f"watchdog: last poll failed ({self.watchdog.last_poll_error})"
        last = self.watchdog.last_poll_wall           # set only when a poll finishes
        if last is None or time.monotonic() - last > self.watchdog_stale_s:
            return "watchdog: no recent poll"
        return None

    # ---- one check --------------------------------------------------------------------------------------
    def check_once(self) -> dict:
        failures = [f for f in [self._probe_graph(), *self._probe_gateways(), self._probe_watchdog()] if f]
        self.failures = failures
        now = self.clock()
        if not failures and not self.tripped:
            self.last_beat = now                    # beat only when every part answered
        elif not self.tripped and now - self.last_beat > self.timeout_s:
            self.trip("heartbeat missed: " + "; ".join(failures or ["no beat"]))
        return {"beat": not failures and not self.tripped, "failures": failures, "tripped": self.tripped,
                "since_beat_s": round(now - self.last_beat, 1)}

    def trip(self, reason: str) -> None:
        self.tripped = reason
        self.gateway.set_failsafe(reason)

    def clear(self, person: str) -> None:
        """A person clears the fail-safe after checking. The next beat needs every probe to pass again."""
        self.tripped = None
        self.last_beat = self.clock()
        self.gateway.clear_failsafe()
        self.cleared_by = person

    # ---- background loop --------------------------------------------------------------------------------
    def start(self, every_s: float = 5.0) -> "SelfWatch":
        def loop():
            while not self._stop.wait(every_s):
                self.check_once()
        self._thread = threading.Thread(target=loop, name="coldguard-selfwatch", daemon=True)
        self._thread.start()
        return self

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=5)
