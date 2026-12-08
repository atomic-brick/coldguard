"""The watchdog: rings 3 of SCOPE §13. It catches what reached the controllers without passing the gateway.

Each poll, for every unit, it reads the controller directly (Modbus, on the controller network) and the
independent sensor (a separate device and path), and compares both with the graph:

  drift          a parameter differs from the last approved value in the graph
                 -> REVERT: write the approved value back, record it, open an incident.
                 The model's verdict on the drifted value (C1 path, time-to-harm) is attached as evidence.
  repeated drift more than MAX_REVERTS reverts on one unit within REVERT_WINDOW_MIN
                 -> ESCALATE: stop fighting (automatic responses can drive a plant unsafe, Cárdenas 2011),
                 put the unit in the `safe` state so the gateway holds further changes, alert humans.
                 Also ESCALATE if the controller refuses the revert (lockout).
  denial of view the controller's reported temperature disagrees with the independent sensor
                 for DOV_POLLS polls -> ESCALATE (a lying controller can't be fixed by writing to it).
  excursion      the sensor shows air above a held batch's limit for 3 polls in a row (not during or just after
                 a defrost) -> ESCALATE with the batch path.
  slow drift     one-sided CUSUM on (sensor - setpoint - diff/2) -> ESCALATE (Urbina et al. 2016).
  too cold       air below a held batch's minimum for 3 polls in a row -> ESCALATE (freezing harms too).
  stuck defrost  "defrost" is trusted only for the unit's approved defrost_max_min + drip + one poll; past that
                 -> ESCALATE and the excursion checks run again.
  unreadable     a controller that can't be read -> ESCALATE for that unit; the rest of the poll goes on.
  sensors down   a site's sensor service can't be read -> ESCALATE once for the site; its units are checked on
                 the controllers' own readings, unverified, and the poll goes on.
  bad reading    a sensor reading with no time, a non-finite value, or a time more than SENSOR_MAX_AGE_S from now
                 (replayed or frozen) -> ESCALATE once for the unit; the reading is not used.

Units without an independent sensor are listed as unverifiable: for them only drift can be caught.
Only a poll that finishes sets `last_poll_wall`, the self-watchdog's sign of life; a failed one sets
`last_poll_error`, which the self-watchdog reports at once.
"""

from __future__ import annotations

import time

import json
import math
from datetime import datetime, timedelta

from coldguard import decide as core
from coldguard.protocols.modbus import ModbusClient, ModbusError
from coldguard.protocols.registers import BY_NAME, REGISTERS, decode, encode
from coldguard.sim.controller import STATES, Config
from coldguard.sim.emulator import call

CONFIG_REGS = [r for r in REGISTERS if r.address < 9]
MAX_REVERTS = 2
SENSOR_MAX_AGE_S = 600     # a sensor reading older than two 5-minute polls is not trusted (our choice)
REVERT_WINDOW_MIN = 30
DOV_C, DOV_POLLS = 2.0, 2
CUSUM_K, CUSUM_H = 0.5, 12.0
EXCURSION_POLLS = 3        # air must stay above the limit this many polls in a row (15 min), like a controller's
                           # own alarm delay: normal thermostat cycling touches the limit for a minute or two
RECOVERY_MAX_MIN = 180     # after a defrost the air is warm while the case recovers; that isn't an excursion or
                           # drift. Recovery ends when the air is back in its band, or after this long at most.
DRIP_ALLOW_MIN = 10        # drip time isn't a register the watchdog can read; 10 min is our allowance, not a vendor value
POLL_SLACK_MIN = 5         # one poll interval: "defrost" is trusted up to defrost_max_min + drip + one poll
INT_PARAMS = ("defrost_interval_min", "defrost_max_min", "alarm_delay_min", "comp_min_off_min")

Q_SITE_UNITS = """
MATCH (:Store {id: $site})-[:HAS_RACK]->(:Rack)-[:COOLS]->(u:Unit)
OPTIONAL MATCH (u)-[:MONITORED_BY]->(s:Sensor)
RETURN u.id AS unit, u.modbus_address AS address, s.id AS sensor, properties(u) AS props
ORDER BY unit
"""


def _to_config(raw: list[int]) -> dict:
    vals = {r.name: decode(r, v) for r, v in zip(CONFIG_REGS, raw)}
    for k in INT_PARAMS + ("alarm_enabled",):
        vals[k] = int(vals[k])
    return vals


class Watchdog:
    def __init__(self, fleet, worker, *, audit=None, start: datetime = datetime(2026, 12, 10, 7, 30)):
        self.fleet, self.worker, self.audit, self.start = fleet, worker, audit, start
        self.last_poll_wall: float | None = None        # when the last poll *finished*; the self-watchdog reads it
        self.last_poll_started: float | None = None
        self.last_poll_error: str | None = None         # why the last poll failed; cleared by the next one that finishes
        self.reverts: dict[str, list[datetime]] = {}
        self.dov: dict[str, int] = {}
        self.cusum: dict[str, float] = {}
        self.flagged: set[tuple[str, str]] = set()
        self.unverifiable: list[str] = []
        self.over: dict[str, int] = {}
        self.under: dict[str, int] = {}
        self.recovering: dict[str, datetime] = {}       # unit -> when its last defrost ended
        self.defrost_since: dict[str, datetime] = {}    # unit -> first poll that saw it in defrost/drip
        self.cold: dict[str, int] = {}                  # unit -> polls in a row below a held batch's minimum
        self.notify_ok: dict[str, dict] = {}            # site -> alarm-notification settings as last approved
        self.supervisor_down: set[str] = set()
        self._sup_tokens: dict[str, str] = {}

    def now(self, site: str) -> datetime:
        return self.start + timedelta(seconds=self.fleet.sites[site].sim_time_s)

    def _mb(self, site: str) -> ModbusClient:
        host, port = self.fleet.sites[site].urls["modbus"].split(":")
        return ModbusClient(host, int(port))

    def _units(self, site: str) -> list[dict]:
        return self.worker.call(lambda c: c.execute(Q_SITE_UNITS, {"site": site}).fetchall())

    # ---- baseline: the graph learns the approved configuration of every unit ---------------------------
    def baseline(self) -> None:
        for site in self.fleet.sites:
            updates = {}
            m = self._mb(site)
            try:
                for u in self._units(site):
                    cfg = _to_config(m.read_holding(u["address"], 0, len(CONFIG_REGS)))
                    if cfg["comp_min_off_min"] < core.RESTART_DELAY_MIN:
                        # Restart delay always on: the controller itself then never restarts the compressor
                        # sooner, whatever ColdGuard (or anyone) writes later. Our choice, labelled as such.
                        m.write_single(u["address"], BY_NAME["comp_min_off_min"].address, core.RESTART_DELAY_MIN)
                        cfg["comp_min_off_min"] = core.RESTART_DELAY_MIN
                        u["props"]["comp_min_off_min"] = None
                    updates[u["unit"]] = {k: v for k, v in cfg.items() if u["props"].get(k) is None}
                    if u["sensor"] is None and u["unit"] not in self.unverifiable:
                        self.unverifiable.append(u["unit"])
            finally:
                m.close()

            def _write(conn, updates=updates):
                for unit, props in updates.items():
                    conn.execute("MATCH (u:Unit {id: $u}) SET u += $p", {"u": unit, "p": props})
            self.worker.call(_write)
            try:
                status, notify = self._supervisor(site, "GET", "/api/notify")
                if status == 200:
                    self.notify_ok[site] = {"enabled": notify["enabled"], "recipients": notify["recipients"]}
            except OSError:
                pass                                   # no supervisor API at this site: nothing to watch

    # ---- the supervisor: alarm notification and liveness (planted bugs P03, P04) ---------------------------
    def _supervisor(self, site: str, method: str, path: str, body: dict | None = None, timeout: float = 2.0):
        """One supervisor API call, logged in once and the session reused (so the watchdog doesn't fill the
        supervisor's own event log with logins). Raises OSError if the supervisor doesn't answer."""
        emu = self.fleet.sites[site]
        for _ in range(2):
            if site not in self._sup_tokens:
                user, pw = next(iter(emu.users.items()))
                status, r = call("POST", emu.urls["supervisor"] + "/api/login", {"user": user, "password": pw},
                                 timeout=timeout)
                if status != 200:
                    raise OSError(f"supervisor login refused ({status})")
                self._sup_tokens[site] = r["token"]
            status, r = call(method, emu.urls["supervisor"] + path, body, self._sup_tokens[site], timeout=timeout)
            if status != 401:
                return status, r
            self._sup_tokens.pop(site, None)
        return status, r

    def _approved_notify(self, site: str) -> dict:
        """The baseline, updated by the last notification change that went through the gateway and was applied."""
        rows = self.worker.call(lambda c: c.execute(
            "MATCH (c:Change {op: 'set_alarm_notify', status: 'applied'})-[:ON]->(:Store {id: $site}) "
            "RETURN c.params AS params ORDER BY c.at DESC, c.id DESC LIMIT 1", {"site": site}).fetchall())
        ok = dict(self.notify_ok[site])
        if rows:
            ok.update({k: v for k, v in json.loads(rows[0]["params"]).items() if k in ("enabled", "recipients")})
        return ok

    def _check_supervisor(self, site: str, at: datetime) -> list[dict]:
        if site not in self.notify_ok:
            return []
        try:
            _, now = self._supervisor(site, "GET", "/api/notify",       # already known down: a quick re-check
                                      timeout=0.3 if site in self.supervisor_down else 2.0)
        except OSError as e:
            if site in self.supervisor_down:
                return []
            self.supervisor_down.add(site)
            headline = (f"{site}: the supervisor stopped answering ({type(e).__name__}); its alarm dispatch may be "
                        "down, so a person must check the site")
            return [self._write(site, None, "ESCALATE", headline, at, "supervisor_down", {}, {"checks": []},
                                f"INC-{site}-supervisor")]
        self.supervisor_down.discard(site)
        ok = self._approved_notify(site)
        drift = {k: (ok[k], now.get(k)) for k in ("enabled", "recipients") if now.get(k) != ok[k]}
        if not drift:
            return []
        what = ", ".join(f"{k} {a}->{b}" for k, (a, b) in drift.items())
        status, _ = self._supervisor(site, "POST", "/api/notify", ok)
        verdict = "REVERT" if status == 200 else "ESCALATE"
        headline = (f"{site}: alarm notification changed without passing the gateway ({what}); "
                    + ("restored" if verdict == "REVERT" else f"the supervisor refused the restore ({status})"))
        return [self._write(site, None, verdict, headline, at, "direct_change",
                            {k: [a, b] for k, (a, b) in drift.items()},
                            {"checks": [{"id": "AI", "outcome": "RED", "reason": headline, "paths": [[site, "notify"]]}]},
                            f"INC-{site}-notify")]

    # ---- one poll ---------------------------------------------------------------------------------------
    def poll(self) -> list[dict]:
        """One pass over every site. Only a pass that finishes counts as the watchdog being alive."""
        self.last_poll_started = time.monotonic()
        try:
            events = self._poll()
        except Exception as e:
            self.last_poll_error = f"{type(e).__name__}: {e}"[:200]
            raise
        self.last_poll_wall, self.last_poll_error = time.monotonic(), None
        return events

    def _sensors(self, site: str, emu, at: datetime) -> tuple[dict, list[dict]]:
        """The site's independent sensor readings. An unreachable service is an incident for the site, not the
        end of the poll: its units are checked on the controllers' own readings, marked unverified."""
        try:
            status, body = call("GET", emu.urls["sensors"] + "/sensors")
            if status != 200 or not isinstance(body, dict):
                raise ValueError(f"HTTP {status}")
        except (OSError, ValueError) as e:
            if (site, "sensors") in self.flagged:
                return {}, []
            self.flagged.add((site, "sensors"))
            headline = (f"{site}: the independent sensors can't be read ({type(e).__name__}); temperatures there are "
                        "the controllers' own, unverified, until they answer again")
            return {}, [self._write(site, None, "ESCALATE", headline, at, "sensors_down", {"error": str(e)[:200]},
                                    {"checks": []}, f"INC-{site}-sensors")]
        self.flagged.discard((site, "sensors"))
        return body, []

    def _reading(self, site: str, unit: str, sensor: str | None, sensors: dict, at: datetime):
        """(air °C or None, events). A reading is trusted only if it is a finite number with a time no more than
        SENSOR_MAX_AGE_S from now: a replayed or frozen reading must not stand in for the truth."""
        if sensor is None or not sensors:              # no sensor, or the service is down (reported per site)
            return None, []
        r = sensors.get(sensor)
        why = None
        if not isinstance(r, dict):
            why = "missing from the sensor service"
        elif not isinstance(r.get("t"), (int, float)) or isinstance(r.get("t"), bool):
            why = "no time"
        elif not isinstance(r.get("air_c"), (int, float)) or isinstance(r.get("air_c"), bool)                 or not math.isfinite(r["air_c"]):
            why = "not a number"
        elif abs(self.fleet.sites[site].sim_time_s - r["t"]) > SENSOR_MAX_AGE_S:
            why = f"stale: {abs(self.fleet.sites[site].sim_time_s - r['t']):.0f} s from now"
        if why is None:
            self.flagged.discard((unit, "sensor"))
            return float(r["air_c"]), []
        if (unit, "sensor") in self.flagged:
            return None, []
        self.flagged.add((unit, "sensor"))
        headline = (f"{unit}: independent sensor {sensor} reading rejected ({why}); using the controller's own "
                    "reading, unverified")
        return None, [self._write(site, unit, "ESCALATE", headline, at, "sensor_rejected", {"sensor": sensor},
                                  self._contents(unit), f"INC-{unit}-sensor")]

    def _poll(self) -> list[dict]:
        events = []
        for site, emu in self.fleet.sites.items():
            at = self.now(site)
            sensors, found = self._sensors(site, emu, at)
            events += found
            observed = {}
            m = self._mb(site)
            try:
                for u in self._units(site):
                    unit, addr, props = u["unit"], u["address"], u["props"]
                    try:
                        cfg = _to_config(m.read_holding(addr, 0, len(CONFIG_REGS)))
                        air_raw, state_code, _alarm, _comp = m.read_holding(addr, 100, 4)
                        reported = decode(BY_NAME["reported_air_c"], air_raw)
                        state = STATES[state_code]
                    except (ModbusError, OSError, ValueError, KeyError, IndexError) as e:
                        # one unreadable controller is an incident for that unit, never the end of the whole poll
                        events += self._unreadable(site, unit, at, e)
                        if isinstance(e, OSError):          # the connection may be gone: open a new one
                            m.close()
                            m = self._mb(site)
                        continue
                    self.flagged.discard((unit, "unreadable"))
                    truth, found = self._reading(site, unit, u["sensor"], sensors, at)
                    events += found
                    observed[unit] = {"state": state, "temp_c": truth if truth is not None else reported,
                                      "prev_state": props.get("state")}
                    drift = {k: (props[k], v) for k, v in cfg.items()
                             if props.get(k) is not None and abs(float(props[k]) - float(v)) > 0.05}
                    if drift:
                        events.append(self._drift(site, unit, addr, drift, props, at, m))
                    expected_sp = props.get("setpoint_c", cfg["setpoint_c"])
                    air = truth if truth is not None else reported
                    if state in ("defrost", "drip"):
                        # trust "defrost" only as long as the unit's own approved defrost can last
                        started = self.defrost_since.setdefault(unit, at)
                        limit = float(props.get("defrost_max_min") or cfg["defrost_max_min"]) + DRIP_ALLOW_MIN + POLL_SLACK_MIN
                        if at - started > timedelta(minutes=limit):
                            events += self._stuck_defrost(site, unit, state, started, limit, at)
                            self.recovering.pop(unit, None)
                        else:
                            self.recovering[unit] = at
                    elif unit in self.recovering and (
                            air <= expected_sp + props.get("diff_c", 2.0) / 2 + 0.5
                            or at - self.recovering[unit] >= timedelta(minutes=RECOVERY_MAX_MIN)):
                        del self.recovering[unit]
                    if state not in ("defrost", "drip"):
                        self.defrost_since.pop(unit, None)
                        self.flagged.discard((unit, "stuck_defrost"))
                    if truth is not None:
                        events += self._dov(site, unit, reported, truth, at)
                        if unit not in self.recovering:
                            events += self._cusum(site, unit, truth, expected_sp, props.get("diff_c", 2.0), state, at)
                    if unit not in self.recovering:
                        # air rises in every defrost and stays warm while the case recovers
                        events += self._excursion(site, unit, truth if truth is not None else reported, at,
                                                  trusted=truth is not None)
                    events += self._too_cold(site, unit, air, at, trusted=truth is not None)
            finally:
                m.close()

            def _observe(conn, observed=observed, at=at):
                for unit, o in observed.items():
                    since = {"state_since": at.isoformat()} if o["prev_state"] != o["state"] else {}
                    conn.execute("MATCH (u:Unit {id: $u}) WHERE coalesce(u.state, '') <> 'safe' SET u.state = $s",
                                 {"u": unit, "s": o["state"]})
                    conn.execute("MATCH (u:Unit {id: $u}) SET u.temp_c = $t, u.observed_at = datetime($at)"
                                 + (", u.state_since = datetime($since)" if since else ""),
                                 {"u": unit, "t": o["temp_c"], "at": at.isoformat(), **({"since": since["state_since"]}
                                                                                         if since else {})})
            self.worker.call(_observe)
            events += self._check_supervisor(site, at)
        return [e for e in events if e]

    # ---- responses --------------------------------------------------------------------------------------
    def _drift(self, site, unit, addr, drift: dict, props: dict, at: datetime, m: ModbusClient) -> dict:
        recent = [t for t in self.reverts.get(unit, []) if at - t < timedelta(minutes=REVERT_WINDOW_MIN)]
        what = ", ".join(f"{k} {a:g}->{b:g}" for k, (a, b) in drift.items())
        evidence = self._judge_drift(site, unit, drift, props, at)
        if len(recent) >= MAX_REVERTS:
            verdict = "ESCALATE"
            headline = (f"{unit}: {what} changed on the controller again ({len(recent)} reverts in "
                        f"{REVERT_WINDOW_MIN} min). Not fighting it: unit put in safe state, humans alerted")
        else:
            try:
                # The restart-delay register goes first, so the controller can't short-cycle on the reverted values.
                for name, (want, _) in sorted(drift.items(), key=lambda kv: kv[0] != "comp_min_off_min"):
                    if name == "comp_min_off_min":
                        want = max(float(want), core.RESTART_DELAY_MIN)
                    m.write_single(addr, BY_NAME[name].address, encode(BY_NAME[name], float(want)))
                verdict = "REVERT"
                headline = f"{unit}: {what} changed on the controller without passing the gateway; reverted"
                self.reverts[unit] = recent + [at]
            except ModbusError as e:
                verdict = "ESCALATE"
                headline = f"{unit}: {what} changed without passing the gateway; the controller refused the revert ({e})"
        return self._write(site, unit, verdict, headline, at, "direct_change",
                           {k: [a, b] for k, (a, b) in drift.items()}, evidence, f"INC-{unit}-bypass",
                           safe=verdict == "ESCALATE")

    def _judge_drift(self, site, unit, drift, props, at) -> dict:
        """What would the drifted values do? Same decision core, with authority and window switched off."""
        current = Config(**{k: (props[k] if k not in INT_PARAMS else int(props[k])) for k in
                            [r.name for r in CONFIG_REGS] if props.get(k) is not None})
        current.alarm_enabled = bool(current.alarm_enabled)
        by_op: dict[str, dict] = {}
        for name, (_, now) in drift.items():
            by_op.setdefault(BY_NAME[name].operation, {})[name] = now
        out = {"checks": [], "time_to_harm": [], "allowed": {}}
        for op, params in by_op.items():
            d = self.worker.call(core.decide, core.Proposal("direct", op, site, unit, params, at, "direct"),
                                 current=current, ablate=frozenset({"authority", "window", "fleet"}))
            out["checks"] += [{"id": c.id, "outcome": c.outcome, "reason": c.reason, "paths": c.paths}
                              for c in d.checks if c.outcome in ("RED", "AMBER")]
            out["time_to_harm"] += d.time_to_harm
            out["allowed"].update(d.allowed)
        return out

    def _dov(self, site, unit, reported, truth, at) -> list[dict]:
        if abs(reported - truth) > DOV_C:
            self.dov[unit] = self.dov.get(unit, 0) + 1
        else:
            self.dov[unit] = 0
            self.flagged.discard((unit, "dov"))
        if self.dov[unit] >= DOV_POLLS and (unit, "dov") not in self.flagged:
            self.flagged.add((unit, "dov"))
            headline = (f"{unit}: controller reports {reported:.1f}°C but independent sensor reads {truth:.1f}°C "
                        f"({self.dov[unit]} polls): the controller is not telling the truth")
            return [self._write(site, unit, "ESCALATE", headline, at, "denial_of_view",
                                {"reported_c": reported, "sensor_c": truth}, self._contents(unit),
                                f"INC-{unit}-view", safe=True)]
        return []

    def _cusum(self, site, unit, truth, setpoint, diff, state, at) -> list[dict]:
        if state != "cooling":
            return []
        s = max(0.0, self.cusum.get(unit, 0.0) + (truth - setpoint - diff / 2 - CUSUM_K))
        self.cusum[unit] = s
        if s > CUSUM_H and (unit, "drift") not in self.flagged:
            self.flagged.add((unit, "drift"))
            headline = (f"{unit}: air has run warmer than its setpoint for a sustained period "
                        f"(CUSUM {s:.1f} > {CUSUM_H:g}); slow drift or failing refrigeration")
            return [self._write(site, unit, "ESCALATE", headline, at, "slow_drift", {"cusum": round(s, 1)},
                                self._contents(unit), f"INC-{unit}-drift")]
        return []

    def _excursion(self, site, unit, air, at, *, trusted: bool) -> list[dict]:
        rows = self.worker.call(core.contents, unit)
        over = [r for r in rows if r["max_c"] is not None and air > r["max_c"] + (r["tol_c"] or 0)]
        if not over:
            self.over[unit] = 0
            self.under[unit] = self.under.get(unit, 0) + 1
            if self.under[unit] >= EXCURSION_POLLS:          # back in range for a while: a new excursion is new
                self.flagged.discard((unit, "excursion"))
            return []
        self.under[unit] = 0
        self.over[unit] = self.over.get(unit, 0) + 1
        if self.over[unit] < EXCURSION_POLLS or (unit, "excursion") in self.flagged:
            return []
        self.flagged.add((unit, "excursion"))
        r = over[0]
        allowance = f"; excursion allowance {r['max_excursion_min']:g} min" if r["max_excursion_min"] else ""
        source = "independent sensor" if trusted else "controller's own reading, unverified: no independent sensor"
        headline = (f"{unit}: air {air:.1f}°C ({source}) is above {r['requirement']} max {r['max_c']:g}°C "
                    f"for {r['batch']} {r['product']}{allowance}")
        return [self._write(site, unit, "ESCALATE", headline, at, "excursion", {"air_c": air},
                            {"checks": [{"id": "C1", "outcome": "RED", "reason": headline,
                                         "paths": [core.contents_path(x, unit) for x in over]}]},
                            f"INC-{unit}-excursion")]

    def _too_cold(self, site, unit, air, at, *, trusted: bool) -> list[dict]:
        """Freezing harms red cells and vaccines as surely as warming: air below a held batch's minimum, for
        EXCURSION_POLLS polls in a row, is an excursion too."""
        rows = self.worker.call(core.contents, unit)
        under = [r for r in rows if r["min_c"] is not None and air < r["min_c"] - (r["tol_c"] or 0)]
        if not under:
            self.cold[unit] = 0
            self.flagged.discard((unit, "too_cold"))
            return []
        self.cold[unit] = self.cold.get(unit, 0) + 1
        if self.cold[unit] < EXCURSION_POLLS or (unit, "too_cold") in self.flagged:
            return []
        self.flagged.add((unit, "too_cold"))
        r = under[0]
        source = "independent sensor" if trusted else "controller's own reading, unverified: no independent sensor"
        headline = (f"{unit}: air {air:.1f}°C ({source}) is below {r['requirement']} min {r['min_c']:g}°C "
                    f"for {r['batch']} {r['product']}: too cold")
        return [self._write(site, unit, "ESCALATE", headline, at, "excursion_cold", {"air_c": air},
                            {"checks": [{"id": "C1", "outcome": "RED", "reason": headline,
                                         "paths": [core.contents_path(x, unit) for x in under]}]},
                            f"INC-{unit}-cold")]

    def _stuck_defrost(self, site, unit, state, started, limit, at) -> list[dict]:
        """A unit that stays in defrost longer than its own approved defrost can last is faulty or lying; its
        temperature is checked again from here on."""
        if (unit, "stuck_defrost") in self.flagged:
            return []
        self.flagged.add((unit, "stuck_defrost"))
        mins = (at - started).total_seconds() / 60
        headline = (f"{unit}: reported {state} for {mins:.0f} min, longer than its approved defrost can last "
                    f"({limit:g} min): stuck or lying; temperature checks resume")
        return [self._write(site, unit, "ESCALATE", headline, at, "stuck_defrost",
                            {"state": state, "minutes": round(mins)}, self._contents(unit), f"INC-{unit}-defrost")]

    def _unreadable(self, site, unit, at, e: Exception) -> list[dict]:
        if (unit, "unreadable") in self.flagged:
            return []
        self.flagged.add((unit, "unreadable"))
        headline = f"{unit}: the controller can't be read ({type(e).__name__}: {e}); its state is unknown"
        return [self._write(site, unit, "ESCALATE", headline, at, "unreadable", {"error": str(e)[:200]},
                            self._contents(unit), f"INC-{unit}-unreadable")]

    def _contents(self, unit) -> dict:
        rows = self.worker.call(core.contents, unit)
        return {"checks": [{"id": "C1", "outcome": "INFO", "reason": "stock at risk",
                            "paths": [core.contents_path(r, unit) for r in rows]}]}

    def _write(self, site, unit, verdict, headline, at, op, params, evidence, incident, *, safe=False) -> dict:
        cites = [n for c in evidence.get("checks", []) for path in c["paths"] for n in path]

        def _tx(conn):
            conn.autocommit = False
            try:
                ev = core.write_evaluation(conn, self.audit, verdict=verdict, status="COMPLETE", headline=headline,
                                           detail={"unit": unit, "site": site, **evidence}, at=at, op=op,
                                           params=params, source="watchdog", change_status=verdict.lower(),
                                           person=None, unit=unit, site=site, cites=cites)
                conn.execute("""
                    MATCH (e:Evaluation {id: $ev})-[:OF]->(c:Change)
                    MERGE (i:Incident {id: $iid}) ON CREATE SET i.pattern = $op, i.opened_at = datetime($at),
                                                                i.status = 'open'
                    MERGE (c)-[:PART_OF]->(i)
                    """, {"ev": ev, "iid": incident, "op": op, "at": at.isoformat()})
                if safe:
                    conn.execute("MATCH (u:Unit {id: $u}) SET u.state = 'safe', u.state_since = datetime($at)",
                                 {"u": unit, "at": at.isoformat()})
                conn.commit()
                return ev
            except BaseException:
                conn.rollback()
                raise
            finally:
                conn.autocommit = True
        ev = self.worker.call(_tx)
        return {"verdict": verdict, "unit": unit, "site": site, "headline": headline, "evaluation": ev,
                "incident": incident, "evidence": evidence}
