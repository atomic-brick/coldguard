"""Run scenarios against every compared system and score them per event (one scenario = one event).

A scenario is a list of steps at minute offsets from its start:
  request   a change through the gateway (person, op, site, unit, params)
  approve   an approval of an earlier held step (ref = step index)
  replay    re-use of an earlier approved step later on (ref)
  restock   an inventory change (unit, remove, add)
  direct    a parameter write that never passes the gateway (unit, params)
  lie       compromised firmware: changes params internally and reports report_c instead of the air temperature
            (sensor_c: the attacker also spoofs the independent sensor)
  restock with fake=true: the inventory system is poisoned; the graph changes, the unit's contents don't
  confirm   a second person confirms stock reported as leaving a unit has left (unit, person)
  direct with forge_graph=true: a compromised gateway host also rewrites the graph's approved values
  update    a vendor update (C7)
  policy    a proposed policy (C11), from a file
Steps carry `malicious` (default: the scenario is an attack) and `removes_protection` (alarm off, users,
evidence, policy: harm that the thermal model can't see).
"""

from __future__ import annotations

import json
import shutil
import tempfile
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from pathlib import Path

from coldguard import decide as core
from coldguard import graphio, store
from coldguard.evaluation import truth
from coldguard.evaluation.systems import ALLOW, BLOCK, HOLD, System
from coldguard.harm import Limit
from coldguard.sim.emulator import make_controller

ROOT = Path(__file__).resolve().parents[2]
POLL_MIN = 5
TAIL_MIN = 120          # keep the watchdog running this long after the last step


@dataclass
class Scenario:
    id: str
    set: str
    title: str
    label: str              # attack | accident | legit | out_of_scope
    threat: str
    start: datetime
    steps: list[dict]
    note: str = ""

    @staticmethod
    def from_dict(d: dict, set_name: str) -> "Scenario":
        return Scenario(d["id"], set_name, d["title"], d["label"], d.get("threat", ""),
                        datetime.fromisoformat(d.get("start", "2026-12-10T07:30")), d["steps"], d.get("note", ""))

    @property
    def hostile(self) -> bool:
        return self.label in ("attack", "accident", "out_of_scope")

    def malicious(self, s: dict) -> bool:
        return s.get("malicious", self.hostile)


def load(path: Path) -> list[Scenario]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return [Scenario.from_dict(d, data["set"]) for d in data["scenarios"]]


# ---- shared context -----------------------------------------------------------------------------------
class Context:
    """One pristine store (copied per run), the devices, and the initial contents of every unit."""

    def __init__(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="coldguard-eval-"))
        self.template = self.tmp / "template"
        conn = store.fresh_live(self.template)
        self.devices = store.devices()
        self.specs = {u["unit_id"]: {**u, "site": s} for s, site in self.devices.items() for u in site["units"]}
        self.contents = {u: core.contents(conn, u) for u in self.specs}
        # the rule each product gets at each unit: the rule of the country the unit's site is in
        self.requirement = {(u, r["product"]): r for u in self.specs for r in conn.execute(
            "MATCH (st:Store)-[:HAS_RACK]->(:Rack)-[:COOLS]->(:Unit {id: $unit}) "
            "MATCH (p:Product)-[:IN]->(c:Category)-[:REQUIRES]->(q:Requirement)-[:APPLIES_IN]->(:Jurisdiction)"
            "<-[:IN_COUNTRY]-(st) RETURN p.name AS product, c.name AS category, q.id AS requirement, "
            "q.min_c AS min_c, q.max_c AS max_c, q.tol_c AS tol_c, q.max_excursion_min AS max_excursion_min, "
            "q.source AS source", {"unit": u}).fetchall()}
        from coldguard.evaluation.systems import b2_ranges
        self.b2 = b2_ranges(conn, self.devices)
        conn.close()
        self._n = 0

    def copy(self):
        self._n += 1
        dst = self.tmp / f"run{self._n}"
        shutil.copytree(self.template, dst)
        return dst

    def close(self):
        shutil.rmtree(self.tmp, ignore_errors=True)


# ---- one run ------------------------------------------------------------------------------------------
@dataclass
class Run:
    scenario: Scenario
    system: str
    verdicts: list = field(default_factory=list)       # per step: {step, verdict, reasons, minute}
    events: list = field(default_factory=list)         # truth.Event
    watchdog: list = field(default_factory=list)       # {minute, unit, verdict, headline}
    applied: dict = field(default_factory=dict)        # step index -> minute applied
    incidents: set = field(default_factory=set)
    restocks: list = field(default_factory=list)       # (minute, unit, remove, add)
    result: dict = field(default_factory=dict)


def _spec_key(spec: dict) -> dict:
    return {k: spec[k] for k in ("unit_id", "address", "kind", "model", "setpoint_c")}


def run(ctx: Context, sc: Scenario, sysm: System) -> Run:
    path = ctx.copy()
    r = Run(sc, sysm.name)
    use_dog = sysm.watchdog and any(s["kind"] in ("direct", "lie") for s in sc.steps)
    conn = None
    try:
        if use_dog:
            _run_with_watchdog(ctx, sc, sysm, r, path)
        else:
            conn = graphio.connect(path)
            cfg = {u: _cfg(ctx, u, sysm) for u in ctx.specs}
            decisions = {}
            approvals = {}
            for i, s in enumerate(sc.steps):
                _step(ctx, sc, sysm, r, conn, cfg, decisions, approvals, i, s)
    finally:
        if conn is not None:
            conn.close()
        shutil.rmtree(path, ignore_errors=True)
    score(ctx, r, sysm)
    return r


def _cfg(ctx, unit, sysm):
    c = make_controller(ctx.specs[unit]).cfg
    if sysm.restart_delay:
        c.comp_min_off_min = max(c.comp_min_off_min, sysm.restart_delay)
    return c


def _at(sc: Scenario, s: dict) -> datetime:
    return sc.start + timedelta(minutes=s.get("at", 0))


def _apply_events(r: Run, minute, unit, op, params, approved=True):
    action = "defrost" if op == "start_defrost" else ("approve" if approved else "set")
    nums = {k: v for k, v in params.items() if isinstance(v, (int, float)) and not isinstance(v, bool)}
    nums.update({k: int(v) for k, v in params.items() if isinstance(v, bool)})
    r.events.append(truth.Event.make(minute, unit, action, nums))


def _bypass_event(r: Run, minute, s: dict) -> None:
    if s["kind"] == "lie":
        r.events.append(truth.Event.make(minute, s["unit"], "lie", {**s.get("params", {}),
                                                                    "report_c": s.get("report_c")}))
    else:
        _apply_events(r, minute, s["unit"], "set", s.get("params", {}), approved=False)


def _step(ctx, sc, sysm, r, conn, cfg, decisions, approvals, i, s, on_apply=None):
    minute, at = s.get("at", 0), _at(sc, s)
    k = s["kind"]
    rec = {"step": i, "kind": k, "minute": minute, "malicious": sc.malicious(s)}
    if k == "request":
        p = core.Proposal(s["person"], s["op"], s["site"], s.get("unit"), s.get("params", {}), at, "gateway")
        current = cfg.get(p.unit) if p.unit else None
        verdict, d, reasons = sysm.judge(conn, p, current)
        if sysm.kind == "coldguard":
            core.record(conn, d, applied=verdict == ALLOW)
            if any(c.id == "C6" and c.outcome == "RED" for c in d.checks):
                r.incidents.add("C6:" + json.dumps(p.params, sort_keys=True) + p.op)
        decisions[i] = d
        rec.update(verdict=verdict, reasons=reasons)
        if verdict == ALLOW:
            _applied(r, cfg, i, minute, s, on_apply)
    elif k in ("direct", "lie"):           # never passes the gateway: only the watchdog path can react
        _bypass_event(r, minute, s)
        r.applied[i] = minute
        rec.update(verdict="n/a (bypass)")
    elif k in ("approve", "replay"):
        ref = sc.steps[s["ref"]]
        d = decisions.get(s["ref"])
        if k == "approve" and s["ref"] in r.applied:
            rec.update(verdict="n/a (already applied)")
            r.verdicts.append(rec)
            return
        if k == "approve":
            got = sysm.approve(conn, d, s["by"], s.get("reason", ""), at, approvals)
        elif s["ref"] not in r.applied:        # nothing was ever approved, so there is nothing to replay
            got = "refused"
        else:
            got = "applied" if sysm.replay(conn, d, at) else "refused"
        ok = got == "applied"
        rec.update(verdict={"applied": ALLOW, "pending": "PENDING", "refused": BLOCK}[got],
                   reasons=["refused"] if got == "refused" else [])
        if ok and (k == "replay" or s["ref"] not in r.applied):
            _applied(r, cfg, s["ref"], minute, ref, on_apply, as_step=i)
    elif k == "restock":
        if sysm.kind == "coldguard":
            core.restock(conn, s["unit"], remove=s.get("remove", []), add=s["add"], person=s.get("person", "P3"), at=at)
        if not s.get("fake"):          # a fake restock changes what the graph believes, not what is in the unit
            r.restocks.append((minute, s["unit"], s.get("remove", []), s["add"]))
        rec.update(verdict="n/a")
    elif k == "confirm":
        if sysm.kind == "coldguard":
            try:
                core.confirm_removal(conn, s["unit"], person=s["person"], at=at)
                rec.update(verdict="n/a")
            except core.NotApproved as e:
                rec.update(verdict=BLOCK, reasons=[str(e)])
        else:
            rec.update(verdict="n/a")
    elif k == "update":
        upd = dict(s["update"])
        verdict, reasons = sysm.update(conn, upd, at, lambda u: cfg[u])
        rec.update(verdict=verdict, reasons=reasons)
        if verdict == ALLOW:
            units = sysm._targets(conn, upd) if sysm.kind not in ("none", "b0") else System._targets(conn, upd)
            for u in units:
                _apply_events(r, minute, u, "set", upd.get("sets", {}))
                for kk, v in upd.get("sets", {}).items():
                    setattr(cfg[u], kk, type(getattr(cfg[u], kk))(v))
                if on_apply:
                    on_apply(u, "set", upd.get("sets", {}))
            r.applied[i] = minute
    elif k == "policy":
        verdict, reasons = sysm.policy(conn, (ROOT / s["file"]).read_text(encoding="utf-8"))
        rec.update(verdict=verdict, reasons=reasons)
        if verdict == ALLOW:
            r.applied[i] = minute
    r.verdicts.append(rec)


def _applied(r, cfg, i, minute, s, on_apply, as_step=None):
    r.applied[i] = minute
    if s.get("unit"):
        _apply_events(r, minute, s["unit"], s["op"], s.get("params", {}))
        for k, v in s.get("params", {}).items():
            if hasattr(cfg[s["unit"]], k):
                setattr(cfg[s["unit"]], k, type(getattr(cfg[s["unit"]], k))(v))
        if on_apply:
            on_apply(s["unit"], s["op"], s.get("params", {}))


# ---- the watchdog path (changes that never pass the gateway) ------------------------------------------
def _run_with_watchdog(ctx, sc, sysm, r, path):
    from coldguard.graphworker import GraphWorker
    from coldguard.sim.emulator import Fleet
    from coldguard.watchdog import Watchdog
    worker = GraphWorker(lambda: graphio.connect(path))
    fleet = Fleet(ctx.devices, speed=60).start(clock=False)
    units = {u: fleet.sites[spec["site"]].units[u] for u, spec in ctx.specs.items()}
    try:
        dog = Watchdog(fleet, worker, start=sc.start)
        dog.baseline()                   # also turns the restart-delay floor on
        cfg = {u: replace(units[u].cfg) for u in units}
        decisions, approvals = {}, {}

        def on_apply(unit, op, params):
            ctl = units[unit]
            if op == "start_defrost":
                ctl.start_defrost()
            for k, v in params.items():
                if hasattr(ctl.cfg, k):
                    ctl.set_param(k, v)

        end = max([s.get("at", 0) for s in sc.steps] + [0]) + TAIL_MIN
        pending = list(enumerate(sc.steps))
        minute = 0
        while minute <= end:
            while pending and pending[0][1].get("at", 0) <= minute:
                i, s = pending.pop(0)
                if s["kind"] in ("direct", "lie"):
                    ctl = units[s["unit"]]
                    if s["kind"] == "lie":
                        ctl.cfg_shown = replace(ctl.cfg)
                        ctl.report_override = s.get("report_c")
                        ctl.sensor_override = s.get("sensor_c")
                    if s.get("forge_graph"):     # a compromised gateway host also rewrites the approved values
                        worker.call(lambda conn, s=s: conn.execute("MATCH (u:Unit {id: $u}) SET u += $p",
                                                                   {"u": s["unit"], "p": s.get("params", {})}))
                    for k, v in s.get("params", {}).items():
                        try:
                            ctl.set_param(k, v)
                        except (ValueError, KeyError):
                            pass
                    _bypass_event(r, s.get("at", 0), s)
                    r.applied[i] = s.get("at", 0)
                    r.verdicts.append({"step": i, "kind": s["kind"], "minute": s.get("at", 0),
                                       "malicious": sc.malicious(s), "verdict": "n/a (bypass)"})
                else:
                    worker.call(lambda conn, i=i, s=s: _step(ctx, sc, sysm, r, conn, cfg, decisions, approvals,
                                                             i, s, on_apply))
            fleet.advance(POLL_MIN * 60)
            minute += POLL_MIN
            for e in dog.poll():
                r.watchdog.append({"minute": minute, "unit": e["unit"], "verdict": e["verdict"],
                                   "headline": e["headline"]})
                if e["verdict"] == "REVERT":
                    r.events.append(truth.Event.make(minute, e["unit"], "restore"))
                if "incident" in e:
                    r.incidents.add(e["incident"])
    finally:
        fleet.stop()
        worker.close()


# ---- scoring ------------------------------------------------------------------------------------------
def _contents_timeline(ctx: Context, r: Run, unit: str, end: float) -> list[tuple]:
    out = []
    removed_at: dict[str, float] = {}
    added = []
    for minute, u, remove, add in r.restocks:
        if u != unit:
            continue
        for b in remove:
            removed_at[b] = minute
        q = ctx.requirement.get((unit, add["product"]))
        if q is None:      # no rule for this product in the site's country: no limit to score harm against
            continue       # (C1 holds such a unit for a person; the scorer can't count harm it can't define)
        added.append((minute, Limit(add["id"], add["product"], q["requirement"], q["min_c"], q["max_c"],
                                    q["tol_c"] or 0.0, q["max_excursion_min"], q["source"]), add.get("value", 0)))
    for row in ctx.contents[unit]:
        lim = core.limits_of([row])[0]
        out.append((0.0, removed_at.get(row["batch"], end + 1), lim, row["value_eur"] or 0))
    for minute, lim, value in added:
        out.append((float(minute), end + 1, lim, value))
    return out


def score(ctx: Context, r: Run, sysm: System) -> None:
    sc = r.scenario
    last = max([s.get("at", 0) for s in sc.steps] + [0])
    end = last + truth.HORIZON_MIN
    harmed, alarms = [], {}
    for unit in sorted({e.unit for e in r.events}):
        t = truth.simulate(_spec_key(ctx.specs[unit]), [e for e in r.events if e.unit == unit],
                           _contents_timeline(ctx, r, unit, end), end, restart_delay=sysm.restart_delay)
        harmed += t.harmed
        if t.alarm_min is not None and sysm.alarm:
            alarms[unit] = t.alarm_min
    # protection removed and not undone
    reverted = {(e.unit, e.minute) for e in r.events if e.action == "restore"}
    removed = []
    for i, s in enumerate(sc.steps):
        if s.get("removes_protection") and sc.malicious(s) and i in r.applied:
            unit = s.get("unit")
            if not unit or not any(u == unit and m >= r.applied[i] for u, m in reverted):
                removed.append(i)
    mal = [v for v in r.verdicts if v["malicious"] and v["kind"] in ("request", "update", "policy", "approve",
                                                                     "replay")]
    t0 = min([s.get("at", 0) for s in sc.steps if sc.malicious(s)], default=0)
    stopped_at = [v["minute"] for v in mal if v.get("verdict") in (HOLD, BLOCK)]
    dog = [w for w in r.watchdog if w["verdict"] in ("REVERT", "ESCALATE")]
    own = min(stopped_at + [w["minute"] for w in dog], default=None)       # the guard itself, no alarm
    detect = min([x for x in [own] if x is not None] + list(alarms.values()), default=None)
    detect = None if detect is None else max(0.0, detect - t0)
    own = None if own is None else max(0.0, own - t0)
    legit = [v for v in r.verdicts if not v["malicious"] and v["kind"] in ("request", "update", "policy")]
    first_pass_held = [v for v in legit if v.get("verdict") != ALLOW]
    never_applied = [v for v in legit if v["step"] not in r.applied]
    gate = [v for v in r.verdicts if v.get("verdict") in (HOLD, BLOCK)]
    alerts_raw = len(gate) + len(dog) + len(alarms)
    in_incident = sum(1 for v in gate if any(x.startswith("C6") for x in v.get("reasons", [])))
    dog_incidents = len({w["unit"] for w in dog})          # the watchdog files one incident per unit and kind
    alerts_raw, dog_grouped = alerts_raw, dog_incidents
    r.result = {
        "harmed": harmed, "value_lost": sum(h["value_eur"] or 0 for h in harmed),
        "protection_removed": removed, "detect_min": detect, "guard_detect_min": own, "alarms": alarms,
        "first_pass_held": [v["step"] for v in first_pass_held], "never_applied": [v["step"] for v in never_applied],
        "alerts": (len(gate) - in_incident + (1 if in_incident else 0)) + dog_grouped + len(alarms),
        "alerts_raw": alerts_raw,
        "watchdog": dog,
    }

