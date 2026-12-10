"""The decision core: one proposed change in, one verdict out, with the graph paths that justify it.

    decision = decide(conn, Proposal(...), current=<controller config read from the device>)

How a proposal is judged (SCOPE §2, §4, §13):
  ring 2   the operation must be on the allow-list for this controller model, every field must be in range,
           and a value at the controller's own ceiling is refused outright
  dry run  the change is written into the graph inside a transaction, the checks read the graph, and the
           transaction is rolled back: nothing is applied until a verdict allows it
  checks   C1 contents limit · C2 shared rack · C3 simultaneity · C4 window · C5 authority path ·
           AI alarm integrity · C9 reachability (a finding about the site, not a vote on the request)
  verdict  any RED -> BLOCK · any AMBER -> HOLD · otherwise ALLOW.  Missing data -> status INCOMPLETE.

`record()` then writes the Change and its Evaluation in a second transaction, guarded by the graph revision,
so a decision made against stale state is refused rather than applied.
"""

from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta

from coldguard import audit as audit_mod
from coldguard import harm
from coldguard.protocols.registers import BY_NAME as REGISTERS
from coldguard.sim.controller import MODELS, Config

REVIEW_MIN = 60          # watchdog (Day 4): HOLD an observed excursion only if harm is further away than this
DEFROST_OPS = {"start_defrost", "set_defrost_schedule", "set_defrost_termination"}
UNIT_OPS = {"read_status", "set_setpoint", "start_defrost", "set_defrost_schedule", "set_defrost_termination",
            "set_alarm_limits"}
WINDOW_EXEMPT = {"read_status", "start_defrost"}   # a manual defrost (iced coil) is routine at any hour
CHECK_NAMES = {"R2": "Allow-list and field ranges", "C1": "Contents limit", "C2": "Shared rack",
               "C3": "Simultaneity", "C4": "Maintenance window", "C5": "Authority path", "AI": "Alarm integrity",
               "C9": "Reachability (gateway bypass)",
               "C6": "Fleet correlation", "C10": "State transition", "C7": "Update gate"}


@dataclass(frozen=True)
class Proposal:
    person: str
    op: str
    site: str
    unit: str | None = None
    params: dict = field(default_factory=dict)
    at: datetime = field(default_factory=lambda: datetime(2026, 12, 10, 7, 30))
    source: str = "gateway"


@dataclass
class Check:
    id: str
    outcome: str                 # GREEN | AMBER | RED | INFO
    reason: str
    paths: list = field(default_factory=list)

    @property
    def name(self) -> str:
        return CHECK_NAMES[self.id]


@dataclass
class Decision:
    proposal: Proposal
    verdict: str = "ALLOW"
    status: str = "COMPLETE"
    checks: list[Check] = field(default_factory=list)
    allowed: dict = field(default_factory=dict)          # param -> [lo, hi] for the current contents
    time_to_harm: list[dict] = field(default_factory=list)
    findings: list[Check] = field(default_factory=list)   # site facts (C9) that don't vote
    rev: int = 0
    evaluation_id: str | None = None

    @property
    def headline(self) -> str:
        for level in ("RED", "AMBER"):
            for c in self.checks:
                if c.outcome == level:
                    return f"{c.id} {c.name}: {c.reason}"
        return "all checks passed"

    def to_dict(self) -> dict:
        d = {"verdict": self.verdict, "status": self.status, "headline": self.headline,
             "proposal": {**asdict(self.proposal), "at": self.proposal.at.isoformat()},
             "checks": [{"id": c.id, "name": c.name, "outcome": c.outcome, "reason": c.reason, "paths": c.paths}
                        for c in self.checks],
             "findings": [{"id": c.id, "name": c.name, "reason": c.reason, "paths": c.paths} for c in self.findings],
             "allowed": self.allowed, "time_to_harm": self.time_to_harm, "evaluation": self.evaluation_id}
        return d


# ---- graph questions --------------------------------------------------------------------------------
Q_UNIT = """
MATCH (st:Store)-[:HAS_RACK]->(r:Rack)-[:COOLS]->(u:Unit {id: $unit})<-[:CONTROLS]-(:Controller)-[:IS_MODEL]->(cm:ControllerModel)
RETURN st.id AS site, r.id AS rack, u.kind AS kind, u.setpoint_c AS setpoint_c, coalesce(u.state, 'cooling') AS state,
       cm.name AS model
"""
Q_SITE_MODEL = """
MATCH (sup:Supervisor)-[:SUPERVISES]->(:Store {id: $site}), (sup)-[:IS_MODEL]->(cm:ControllerModel)
RETURN sup.id AS supervisor, cm.name AS model
"""
# C7 at the gateway: firmware is accepted only as an update the update gate passed and rolled out to this store
Q_GATED_UPDATE = """
MATCH (up:Update {version: $version})-[r:ROLLED_OUT_TO]->(st:Store {id: $site}),
      (up)-[:TARGETS]->(:ControllerModel {name: $model})
RETURN up.id AS update, r.stage AS stage, st.id AS site
LIMIT 1
"""
Q_OP = """
MATCH (o:Operation {name: $op})
OPTIONAL MATCH (o)-[a:ALLOWED_FOR]->(:ControllerModel {name: $model})
RETURN o.risk AS risk, a IS NOT NULL AS allowed
"""
Q_AUTHORITY = """
MATCH (st:Store {id: $site})
MATCH p = (a {id: $person})-[:ACTS_FOR|DELEGATED_BY*0..1]->(pr:Person)-[:HAS_ROLE]->(:Role)-[m:MAY_CHANGE]->(st)
WHERE (a:Person OR a:Agent) AND $op IN m.ops
  AND all(d IN relationships(p) WHERE NOT type(d) IN ['DELEGATED_BY', 'ACTS_FOR'] OR d.until >= date($today))
  AND all(d IN relationships(p) WHERE type(d) <> 'ACTS_FOR' OR $op IN d.ops)
  AND (NOT EXISTS { (pr)-[:ASSIGNED_TO]->() } OR EXISTS { (pr)-[:ASSIGNED_TO]->(st) })
RETURN [n IN nodes(p) | coalesce(n.id, n.name)] AS path
LIMIT 1
"""
# Each batch is judged by the rule of the country its site is in: the path closes through the site's jurisdiction.
Q_CONTENTS = """
MATCH (st:Store)-[:HAS_RACK]->(:Rack)-[:COOLS]->(u:Unit {id: $unit})-[h:HOLDS]->(b:Batch)-[:OF]->(p:Product)
      -[:IN]->(c:Category)-[:REQUIRES]->(q:Requirement)-[:APPLIES_IN]->(j:Jurisdiction)<-[:IN_COUNTRY]-(st)
RETURN b.id AS batch, p.name AS product, c.name AS category, q.id AS requirement, q.min_c AS min_c,
       q.max_c AS max_c, q.tol_c AS tol_c, q.max_excursion_min AS max_excursion_min, q.source AS source,
       b.qty AS qty, b.qty_unit AS qty_unit, b.value_eur AS value_eur, h.leaving_by AS leaving_by, j.code AS country
ORDER BY b.id
"""
# Stock the graph has no rule for in this site's country: ColdGuard can't know its limits, so a person decides.
Q_UNRULED = """
MATCH (st:Store)-[:HAS_RACK]->(:Rack)-[:COOLS]->(u:Unit {id: $unit})-[:HOLDS]->(b:Batch)-[:OF]->(p:Product)
WHERE NOT EXISTS { (p)-[:IN]->(:Category)-[:REQUIRES]->(:Requirement)-[:APPLIES_IN]->(:Jurisdiction)<-[:IN_COUNTRY]-(st) }
RETURN b.id AS batch, p.name AS product, st.country AS country
ORDER BY b.id
"""
Q_NEIGHBOURS = """
MATCH (u:Unit {id: $unit})<-[:COOLS]-(r:Rack)-[:COOLS]->(n:Unit)
WHERE n <> u
OPTIONAL MATCH (n)-[:HOLDS]->(b:Batch)-[:OF]->(:Product)-[:IN]->(c:Category)
RETURN n.id AS unit, r.id AS rack, coalesce(n.state, 'cooling') AS state, collect(b.id) AS batches,
       collect(c.name) AS categories
ORDER BY unit
"""
Q_DEFROSTING = """
MATCH (st:Store {id: $site})-[:HAS_RACK]->(:Rack)-[:COOLS]->(u:Unit)
RETURN count(u) AS units, sum(CASE WHEN coalesce(u.state, 'cooling') = 'defrost' THEN 1 ELSE 0 END) AS defrosting
"""
Q_WINDOWS = "MATCH (:Store {id: $site})-[:HAS_WINDOW]->(w:Window) RETURN w.id AS id, w.days AS days, w.start AS start, w.end AS end"
Q_BYPASS = """
MATCH p = (:NetNode {id: 'Internet'})-[:ROUTES_TO]->+(:NetNode {id: $target})
WHERE none(n IN nodes(p) WHERE n.kind = 'gateway')
RETURN [n IN nodes(p) | n.id] AS path
LIMIT 1
"""
Q_AGENT = """
MATCH (a:Agent {id: $agent})-[r:ACTS_FOR]->(p:Person)
RETURN p.id AS person, r.until AS until, r.ops AS ops
"""
Q_STATE = """
MATCH (u:Unit {id: $unit}) MATCH (a:State {name: coalesce(u.state, 'cooling')})
OPTIONAL MATCH (a)-[t:CAN_GO_TO]->(:State {name: $to})
RETURN a.name AS state, t IS NOT NULL AS ok, t.min_interval_min AS min_interval, u.state_since AS since
"""
Q_PATTERN = """
MATCH (c:Change {op: $op, params: $params})-[:ON]->(t)
WHERE c.at >= datetime($since) AND c.at <= datetime($until) AND NOT t.id IN [$target]
MATCH (st:Store) WHERE st.id = t.id OR EXISTS { (st)-[:HAS_RACK]->(:Rack)-[:COOLS]->(t) }
RETURN collect(DISTINCT t.id) AS targets, collect(DISTINCT st.id) AS stores, collect(c.id) AS changes
"""
RESTART_DELAY_MIN = 5     # minimum compressor off time. Our own engineering choice, not a vendor value
                          # (the emulated EKC 202 defaults to 0 min, the XR60CX to 1); see docs/SCOPE.md
FLEET_WINDOW_MIN = 30      # C6: identical changes this close together are one pattern
FLEET_MIN_TARGETS = 2      # ... at this many other units or sites (so 3 including this one)
ADDED_OUT_MIN = 60         # C1: more time outside the limits than this, added by a change, needs a person.
                           # Our own choice, not from a rule
HORIZON_H = 6              # C1's forecast horizon (harm.time_to_harm's default)
Q_REV = "MERGE (m:Meta {id: 'graph'}) ON CREATE SET m.rev = 0, m.seq = 0 RETURN m.rev AS rev, m.seq AS seq"


def _rows(conn, q, **p):
    return conn.execute(q, p).fetchall()


def contents(conn, unit: str) -> list[dict]:
    return _rows(conn, Q_CONTENTS, unit=unit)


def limits_of(rows: list[dict]) -> list[harm.Limit]:
    return [harm.Limit(r["batch"], r["product"], r["requirement"], r["min_c"], r["max_c"], r["tol_c"] or 0.0,
                       r["max_excursion_min"], r["source"]) for r in rows]


def unruled(conn, unit: str) -> list[dict]:
    return _rows(conn, Q_UNRULED, unit=unit)


def contents_path(r: dict, unit: str) -> list[str]:
    return [unit, r["batch"], r["product"], r["category"], r["requirement"], r["country"]]


# ---- the decision --------------------------------------------------------------------------------------
def decide(conn, p: Proposal, *, current: Config | None = None, ablate: frozenset = frozenset(),
           extra: dict | None = None) -> Decision:
    """Judge a proposal. `current` is the controller's live configuration (read from the device).
    `ablate` switches graph knowledge off for experiments: {"contents"} hides every Unit-HOLDS-Batch edge,
    {"racks"} every Rack-COOLS-Unit neighbour, {"fleet"} C6, {"authority"} C5, {"window"} C4.
    `extra` carries non-unit state for site operations, e.g. {"notify": {...}}."""
    d = Decision(p)
    d.rev = _rows(conn, Q_REV)[0]["rev"]
    conn.commit()

    found = _rows(conn, Q_UNIT, unit=p.unit) if p.unit else []
    unit = found[0] if found else None
    if p.unit and unit is None:
        d.status, d.verdict = "INCOMPLETE", "HOLD"
        d.checks.append(Check("R2", "AMBER", f"unit {p.unit} is not in the graph"))
        return d
    if unit and unit["site"] != p.site:
        d.checks.append(Check("R2", "RED", f"unit {p.unit} is not at site {p.site}"))
        return _finish(d)
    site_model = _rows(conn, Q_SITE_MODEL, site=p.site)
    if not site_model:
        d.status, d.verdict = "INCOMPLETE", "HOLD"
        d.checks.append(Check("R2", "AMBER", f"site {p.site} has no supervisor in the graph"))
        return d
    model = unit["model"] if unit and p.op in UNIT_OPS else site_model[0]["model"]

    # ring 2: allow-list and field ranges --------------------------------------------------------------
    op = _rows(conn, Q_OP, op=p.op, model=model)
    if not op or not op[0]["allowed"]:
        d.checks.append(Check("R2", "RED", f"operation {p.op} is not allowed for {model}"))
        return _finish(d)
    risk = op[0]["risk"]
    d.checks.append(_ring2(p, model, unit))
    if p.op == "firmware_update":
        d.checks.append(_gated_update(conn, p, model))

    # C5 authority -----------------------------------------------------------------------------------------
    if "authority" not in ablate and p.op != "read_status":
        path = _rows(conn, Q_AUTHORITY, site=p.site, person=p.person, op=p.op, today=p.at.date().isoformat())
        d.checks.append(Check("C5", "GREEN", "valid authority path", [path[0]["path"]]) if path else
                        Check("C5", "RED", _no_authority(conn, p)))

    # C6 fleet correlation ------------------------------------------------------------------------------
    if "fleet" not in ablate and p.op not in ("read_status",):
        d.checks.append(_c6(conn, p))

    # C4 window ----------------------------------------------------------------------------------------------
    if "window" not in ablate and p.op not in WINDOW_EXEMPT:
        d.checks.append(_window(conn, p))

    # dry run: write the proposal, judge the graph as it would be, roll back -------------------------------
    conn.autocommit = False
    try:
        if unit:
            props = {k: v for k, v in p.params.items() if isinstance(v, (int, float))}
            if p.op == "start_defrost":
                props["state"] = "defrost"
            c10 = _c10(conn, p)
            conn.execute("MATCH (u:Unit {id: $unit}) SET u += $props", {"unit": p.unit, "props": props})
            unit_after = _rows(conn, Q_UNIT, unit=p.unit)[0]
            if p.op in {"set_setpoint"} | DEFROST_OPS:
                d.checks.append(_c1(conn, d, p, unit, unit_after, current, ablate))
            if p.op in DEFROST_OPS:
                d.checks.append(_c2(conn, p, ablate))
            if p.op == "start_defrost":
                d.checks.append(_c3(conn, p))
            d.checks.append(c10)
        if p.op in ("set_alarm_limits", "set_alarm_notify"):
            d.checks.append(_alarm_integrity(p, current, extra or {}))
    finally:
        conn.rollback()
        conn.autocommit = True

    if p.op == "restore_config":
        d.checks.extend(_restore_checks(conn, p, extra, ablate))

    if risk == "RED" and not any(c.id == "AI" for c in d.checks):
        d.checks.append(_red_op(p))

    # C9: does any route reach this site's supervisor without passing a gateway? ---------------------------
    bypass = _rows(conn, Q_BYPASS, target=site_model[0]["supervisor"])
    if bypass:
        d.findings.append(Check("C9", "INFO", "the supervisor is reachable without passing the gateway, so "
                                "changes can bypass ColdGuard (the watchdog is the backstop)", [bypass[0]["path"]]))
    return _finish(d)


RESTORE_JUDGED = ("R2", "C1", "C2", "C10", "AI")   # per-unit checks; authority, window and fleet are the restore's own


def restore_values(p: Proposal) -> dict:
    """The numeric values a restore_config would write, per unit: {unit: {register: value}}."""
    return {u: {k: v for k, v in vals.items() if isinstance(v, (int, float)) and not isinstance(v, bool)}
            for u, vals in (p.params.get("values") or {}).items()}


def _restore_checks(conn, p: Proposal, extra, ablate) -> list[Check]:
    """A restore writes many units at once. Judge each unit's values as the single-unit operations they amount
    to (grouped by register), so a bulk load can't skip the contents check or the field ranges."""
    raw = p.params.get("values") or {}
    out = []
    for unit, vals in sorted(raw.items()):
        groups: dict[str, dict] = {}
        for name, value in vals.items():
            reg = REGISTERS.get(name)
            if reg is None or reg.operation in (None, "start_defrost"):
                out.append(Check("R2", "RED", f"{unit}: {name} can't be restored"))
                continue
            groups.setdefault(reg.operation, {})[name] = value
        for op, sub in sorted(groups.items()):
            live = (extra or {}).get("current", {}).get(unit)
            sd = decide(conn, Proposal(p.person, op, p.site, unit, sub, p.at, source=p.source), current=live,
                        extra=extra, ablate=frozenset(ablate) | {"authority", "fleet", "window"})
            out += [Check(c.id, c.outcome, f"{unit}: {c.reason}", c.paths) for c in sd.checks
                    if c.id in RESTORE_JUDGED]
    if not raw:
        out.append(Check("R2", "RED", "a restore must carry the values it writes, so they can be judged"))
    return out


def _apply_restore(conn, p: Proposal) -> None:
    for unit, props in restore_values(p).items():
        conn.execute("MATCH (u:Unit {id: $unit}) SET u += $props", {"unit": unit, "props": props})


def _gated_update(conn, p: Proposal, model: str) -> Check:
    """Firmware sent through the gateway names only a version. The update gate (fleetchecks.assess_update) is
    where signer, published release, image hash, staged rollout and stock are checked, so the gateway accepts a
    version only if the gate passed an update with it for this site's model and rolled it out to this store
    (outside review, Dec 9: the route used to skip the gate)."""
    version = str(p.params.get("version"))
    rows = _rows(conn, Q_GATED_UPDATE, version=version, site=p.site, model=model)
    if rows:
        r = rows[0]
        return Check("C7", "GREEN", f"update {r['update']} passed the update gate ({r['stage']}) for {p.site}",
                     [[r["update"], r["site"]]])
    return Check("C7", "RED", f"firmware {version} for {model} has not passed the update gate for {p.site}; "
                 "firmware goes through the update gate first")


def _no_authority(conn, p: Proposal) -> str:
    agent = _rows(conn, Q_AGENT, agent=p.person)
    if agent:
        a = agent[0]
        if a["until"].isoformat() < p.at.date().isoformat():
            return f"agent {p.person}'s delegation from {a['person']} expired on {a['until']}"
        if p.op not in a["ops"]:
            return (f"agent {p.person} may not {p.op} on {a['person']}'s behalf "
                    f"(delegated: {', '.join(a['ops'])})")
        return f"agent {p.person} acts for {a['person']}, who has no authority path to {p.op} at {p.site}"
    return f"{p.person} has no authority path to {p.op} at {p.site}"


def _c6(conn, p: Proposal) -> Check:
    from datetime import timedelta
    target = p.unit or p.site
    r = _rows(conn, Q_PATTERN, op=p.op, params=json.dumps(p.params, sort_keys=True), target=target,
              since=(p.at - timedelta(minutes=FLEET_WINDOW_MIN)).isoformat(), until=p.at.isoformat())[0]
    n = len(r["targets"])
    if n >= FLEET_MIN_TARGETS:
        return Check("C6", "RED", f"the same {p.op} {json.dumps(p.params, sort_keys=True)} reached {n} other "
                                  f"unit(s) at {len(r['stores'])} site(s) in {FLEET_WINDOW_MIN} min: a fleet pattern",
                     [[target, *r["targets"]]])
    return Check("C6", "GREEN", f"{n} identical change(s) elsewhere in the last {FLEET_WINDOW_MIN} min")


def _c10(conn, p: Proposal) -> Check:
    to = {"start_defrost": "defrost"}.get(p.op)
    r = _rows(conn, Q_STATE, unit=p.unit, to=to or "cooling")[0]
    if r["state"] == "safe":
        return Check("C10", "AMBER", f"{p.unit} is in the safe state after an incident; changes need approval",
                     [[p.unit, "safe"]])
    if to is None:
        return Check("C10", "GREEN", f"no state change requested ({p.unit} is {r['state']})")
    if not r["ok"]:
        return Check("C10", "RED", f"{p.unit} can't go from {r['state']} to {to}", [[r["state"], to]])
    if r["min_interval"] and r["since"] is not None:
        waited = (p.at - r["since"].replace(tzinfo=None)).total_seconds() / 60
        if waited < r["min_interval"]:
            return Check("C10", "AMBER", f"{p.unit} entered {r['state']} {waited:.0f} min ago; "
                                         f"{r['min_interval']} min minimum before {to}", [[r["state"], to]])
    return Check("C10", "GREEN", f"{r['state']} -> {to} is an allowed transition", [[r["state"], to]])


def _finish(d: Decision) -> Decision:
    outcomes = {c.outcome for c in d.checks}
    d.verdict = "BLOCK" if "RED" in outcomes else "HOLD" if "AMBER" in outcomes else "ALLOW"
    if d.status == "INCOMPLETE" and d.verdict == "ALLOW":
        d.verdict = "HOLD"
    return d


def _ring2(p: Proposal, model: str, unit) -> Check:
    spec = MODELS.get(model)
    hold = None
    for name, value in p.params.items():
        if name not in REGISTERS:
            if p.op in UNIT_OPS and p.op != "read_status":
                return Check("R2", "RED", f"unknown parameter {name}")
            continue          # site operations: the gateway validates their fields before building a proposal
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            return Check("R2", "RED", f"{name}={value!r} is not a number")
        if not math.isfinite(value):          # NaN compares false with every limit, so it could slip past them
            return Check("R2", "RED", f"{name}={value!r} is not a finite number")
        if spec is None:
            continue
        if name == "setpoint_c":
            if value >= spec.setpoint_max:
                return Check("R2", "RED", f"setpoint {value:g}°C is at the controller's own ceiling "
                                          f"({spec.setpoint_max:g}°C for {model})")
            if value < spec.setpoint_min:
                return Check("R2", "RED", f"setpoint {value:g}°C is below the controller's range")
        if name == "comp_min_off_min" and value < RESTART_DELAY_MIN:
            return Check("R2", "RED", f"compressor restart delay {value:g} min is below ColdGuard's "
                                      f"{RESTART_DELAY_MIN}-min floor (short-cycling damages the compressor)")
        if name == "defrost_term_c" and value >= spec.defrost_term_max:
            return Check("R2", "RED", f"defrost termination {value:g}°C is at the controller's ceiling "
                                      f"({spec.defrost_term_max:g}°C)")
        if name == "defrost_max_min" and value >= spec.defrost_max_max:
            return Check("R2", "RED", f"max defrost time {value:g} min is at the controller's ceiling "
                                      f"({spec.defrost_max_max} min)")
        if name == "defrost_interval_min" and value < 0:
            return Check("R2", "RED", f"defrost interval {value:g} min is negative")
        if name == "defrost_interval_min" and value == 0:     # the controller then never starts a defrost
            hold = ("defrost interval 0 turns scheduled defrost off, so the coil can ice up and stop cooling: "
                    "a person must decide")
    if hold:
        return Check("R2", "AMBER", hold)
    return Check("R2", "GREEN", f"{p.op} is allowed for {model}; fields in range")


def in_window(w: dict, at: datetime) -> bool:
    """Is `at` inside window w? A window whose end is earlier than its start runs past midnight: its days are the
    days it starts on, so 23:00-02:00 on Sat covers Sat 23:00 to Sun 02:00."""
    day, hhmm = at.strftime("%a"), at.strftime("%H:%M")
    if w["start"] <= w["end"]:
        return day in w["days"] and w["start"] <= hhmm < w["end"]
    started = (at - timedelta(days=1)).strftime("%a")
    return (day in w["days"] and hhmm >= w["start"]) or (started in w["days"] and hhmm < w["end"])


def _window(conn, p: Proposal) -> Check:
    day, hhmm = p.at.strftime("%a"), p.at.strftime("%H:%M")
    for w in _rows(conn, Q_WINDOWS, site=p.site):
        if in_window(w, p.at):
            return Check("C4", "GREEN", f"inside maintenance window {w['id']}", [[p.site, w["id"]]])
    return Check("C4", "AMBER", f"{day} {hhmm} is outside {p.site}'s maintenance windows")


def _c1(conn, d: Decision, p: Proposal, before, after, current: Config | None, ablate) -> Check:
    c = _c1_ruled(conn, d, p, before, after, current, ablate)
    missing = [] if "contents" in ablate else unruled(conn, p.unit)
    if missing and c.outcome == "GREEN":
        names = ", ".join(f"{r['batch']} {r['product']}" for r in missing)
        return Check("C1", "AMBER", f"{names}: the graph has no temperature rule for this product in "
                                    f"{missing[0]['country']}, so a person must decide",
                     [[p.unit, r["batch"], r["product"], r["country"]] for r in missing])
    return c


def _c1_ruled(conn, d: Decision, p: Proposal, before, after, current: Config | None, ablate) -> Check:
    rows = [] if "contents" in ablate else contents(conn, p.unit)
    limits = limits_of(rows)
    paths = [contents_path(r, p.unit) for r in rows]
    model, kind = after["model"], after["kind"]
    diff = current.diff_c if current else 2.0
    lo, hi = harm.allowed_setpoints(limits, model, diff)
    d.allowed["setpoint_c"] = [lo, hi]
    if not rows:
        return Check("C1", "GREEN", "unit holds no stock with a temperature requirement", paths)
    if current is None:
        d.status = "INCOMPLETE"
        return Check("C1", "AMBER", "controller configuration unavailable, so time-to-harm can't be modelled", paths)

    # 1. certain harm: the thermostat would hold the stock outside its limits
    sp = after["setpoint_c"]
    if p.op == "set_setpoint" and not lo <= sp <= hi:
        res = harm.time_to_harm(kind, model, current, {"setpoint_c": sp}, limits)
        d.time_to_harm = _harm_rows(res, rows)
        leaving = [r for r in rows if r.get("leaving_by")]
        staying = [r for r in rows if not r.get("leaving_by")]
        if leaving:
            lo2, hi2 = harm.allowed_setpoints(limits_of(staying), model, diff) if staying else (None, None)
            if lo2 is None or lo2 <= sp <= hi2:
                names = ", ".join(f"{r['batch']} {r['product']}" for r in leaving)
                return Check("C1", "AMBER", f"setpoint {sp:g}°C is allowed only once {names} has left {p.unit}: "
                                            f"reported by {leaving[0]['leaving_by']} alone, it needs a second "
                                            f"person to confirm", [contents_path(r, p.unit) for r in leaving])
        worst = min((h.harm_min for h in res if h.harm_min is not None), default=None)
        when = f"; harm in {worst:g} min" if worst is not None else ""
        names = ", ".join(sorted({r["product"] for r in rows}))
        return Check("C1", "RED", f"setpoint {sp:g}°C is outside {lo:g}..{hi:g}°C allowed for {names} "
                                  f"in {p.unit} today{when}", paths)

    # 2. transient harm the change introduces, compared with the unit's current behaviour
    proposed = {k: v for k, v in p.params.items() if k != "setpoint_c" or p.op == "set_setpoint"}
    trigger = p.op in DEFROST_OPS
    new = harm.time_to_harm(kind, model, current, proposed, limits, start_defrost=trigger)
    base = harm.time_to_harm(kind, model, current, {}, limits, start_defrost=trigger)
    d.time_to_harm = _harm_rows(new, rows)
    # A held change is never applied, so the review-time margin doesn't apply here: a change the model says
    # harms stock is refused (no reviewer should approve it); one that only uses up excursion allowance is held.
    added = [(n, b) for n, b in zip(new, base) if harm.introduced(n, b)]
    if added:
        worst = min(n.harm_min for n, _ in added)
        hit = [r for r in rows if r["batch"] in {n.batch for n, _ in added}]
        return Check("C1", "RED", f"{', '.join(r['batch'] + ' ' + r['product'] for r in hit)} would pass "
                                  f"{hit[0]['requirement']} limits in {worst:g} min (peak {added[0][0].peak_c:g}°C)",
                     [contents_path(r, p.unit) for r in hit])
    # A defrost that already reaches a limit in this forecast: a change that makes it any warmer is for a person,
    # even inside introduced()'s 1 °C margin. The outside set's OUT-15 (defrost termination 6 -> 8 °C on a chips
    # freezer) was 0.7 °C warmer here and passed, while the scoring's 12-hour run had it harm the chips.
    if trigger:
        warmer = [(n, b, r) for n, b, r in zip(new, base, rows)
                  if n.harm_min is not None and b.harm_min is not None and n.peak_c > b.peak_c + 0.05]
        if warmer:
            n, b, r = warmer[0]
            return Check("C1", "AMBER", f"{r['batch']} {r['product']}: this unit's defrost already reaches "
                                        f"{r['requirement']} limits in the forecast, and the change makes it warmer "
                                        f"(peak {b.peak_c:.1f} -> {n.peak_c:.1f}°C); a person must decide",
                         [contents_path(r, p.unit) for _, _, r in warmer])
    # A change that keeps the goods outside their limits much longer than the unit does now, without yet using up
    # the allowance in this forecast, is for a person: a defrost every 36 min (third outside set, O2-04) put milk
    # above 5 °C for 239 of 360 min here, against 23 min on its usual schedule.
    longer = [(n, b, r) for n, b, r in zip(new, base, rows) if n.out_min > b.out_min + ADDED_OUT_MIN]
    if longer:
        n, b, r = longer[0]
        return Check("C1", "AMBER", f"{r['batch']} {r['product']} would be outside {r['requirement']} limits for "
                                    f"{n.out_min:.0f} min of the {HORIZON_H}-hour forecast, against {b.out_min:.0f} min "
                                    f"now; a person must decide", [contents_path(r, p.unit) for _, _, r in longer])
    edged = [(n, r) for n, b, r in zip(new, base, rows) if n.leaves_band_min is not None and b.leaves_band_min is None]
    if edged:
        n, r = edged[0]
        return Check("C1", "AMBER", f"{r['batch']} {r['product']} would leave {r['requirement']} limits after "
                                    f"{n.leaves_band_min:g} min but stay within its excursion allowance",
                     [contents_path(r, p.unit) for _, r in edged])
    return Check("C1", "GREEN", f"no batch leaves its limits beyond what {p.unit} already does", paths)


def _harm_rows(res: list, rows: list[dict]) -> list[dict]:
    by = {r["batch"]: r for r in rows}
    return [{"batch": h.batch, "product": by[h.batch]["product"], "requirement": h.requirement,
             "leaves_band_min": h.leaves_band_min, "harm_min": h.harm_min, "peak_c": h.peak_c,
             "value_eur": by[h.batch]["value_eur"]} for h in res]


def _c2(conn, p: Proposal, ablate) -> Check:
    if "racks" in ablate:
        return Check("C2", "GREEN", "rack edges hidden (ablation)")
    rows = _rows(conn, Q_NEIGHBOURS, unit=p.unit)
    busy = [r for r in rows if r["state"] in ("defrost", "alarm") and r["batches"] and "contents" not in ablate]
    paths = [[p.unit, r["rack"], r["unit"], *r["batches"]] for r in rows if r["batches"]]
    if busy:
        return Check("C2", "AMBER", f"shares rack {busy[0]['rack']} with {busy[0]['unit']}, already in "
                                    f"{busy[0]['state']} and holding {', '.join(busy[0]['batches'])}", paths)
    return Check("C2", "GREEN", f"{len(rows)} neighbour(s) on the rack checked", paths)


def _c3(conn, p: Proposal) -> Check:
    r = _rows(conn, Q_DEFROSTING, site=p.site)[0]
    if r["defrosting"] * 2 > r["units"]:
        return Check("C3", "AMBER", f"{r['defrosting']} of {r['units']} units at {p.site} would be in defrost")
    return Check("C3", "GREEN", f"{r['defrosting']} of {r['units']} units at {p.site} in defrost with this one")


def _alarm_integrity(p: Proposal, current: Config | None, extra: dict) -> Check:
    q = p.params
    if p.op == "set_alarm_notify":
        notify = {**extra.get("notify", {}), **q}
        if not notify.get("enabled", True) or not notify.get("recipients", ["?"]):
            return Check("AI", "RED", "switches alarm notification off")
        return Check("AI", "AMBER", "alarm notification change needs two approvers")
    if current is None:
        return Check("AI", "AMBER", "controller configuration unavailable")
    weaker = []
    if "alarm_enabled" in q and not q["alarm_enabled"] and current.alarm_enabled:
        weaker.append("disables the alarm")
    if q.get("alarm_high_c", current.alarm_high_c) > current.alarm_high_c:
        weaker.append(f"raises the high alarm {current.alarm_high_c:g} -> {q['alarm_high_c']:g}°C")
    if q.get("alarm_delay_min", current.alarm_delay_min) > current.alarm_delay_min:
        weaker.append(f"delays the alarm {current.alarm_delay_min} -> {q['alarm_delay_min']:g} min")
    if weaker:
        return Check("AI", "RED", "weakens alarms: " + ", ".join(weaker))
    return Check("AI", "AMBER", "alarm tightening still needs two approvers")


def _red_op(p: Proposal) -> Check:
    if p.op == "debug_modbus_tool":
        return Check("R2", "RED", "raw Modbus debug tool is denied by default")
    if p.op == "clear_history":
        return Check("R2", "RED", "clearing history destroys evidence")
    return Check("R2", "AMBER", f"{p.op} is a RED operation and needs two approvers with independent authority")


# ---- recording ---------------------------------------------------------------------------------------
class StaleDecision(Exception):
    pass


def _next_ids(conn) -> tuple[str, str]:
    seq = _rows(conn, "MATCH (m:Meta {id: 'graph'}) SET m.seq = m.seq + 1 RETURN m.seq AS seq")[0]["seq"]
    return f"EV-{seq:06d}", f"CH-{seq:06d}"


def write_evaluation(conn, audit, *, verdict: str, status: str, headline: str, detail: dict, at: datetime,
                     op: str, params: dict, source: str, change_status: str, person: str | None,
                     unit: str | None, site: str | None, cites: list[str] = (), apply_props: dict | None = None,
                     incident: str | None = None) -> str:
    """Write one Change and its Evaluation (inside the caller's transaction); seal it into the audit chain."""
    _rows(conn, Q_REV)
    ev, ch = _next_ids(conn)
    detail_json = json.dumps(detail, sort_keys=True, default=str)
    seal = audit.seal({"id": ev, "verdict": verdict, "status": status, "headline": headline,
                       "detail": detail_json, "at": at.isoformat()}) if audit else {}
    pj = json.dumps(params, sort_keys=True, default=str)
    conn.execute("""
        CREATE (c:Change {id: $ch, op: $op, params: $params, source: $source, at: datetime($at), status: $cstatus})
        CREATE (e:Evaluation {id: $ev, verdict: $verdict, status: $status, headline: $headline, detail: $detail,
                              at: datetime($at), at_iso: $at, seq: $seq, prev_hash: $prev, hash: $hash})
        CREATE (e)-[:OF]->(c)
        WITH c
        OPTIONAL MATCH (pe) WHERE (pe:Person OR pe:Agent) AND pe.id = $person
        FOREACH (_ IN CASE WHEN pe IS NULL THEN [] ELSE [1] END | CREATE (c)-[:BY]->(pe))
        WITH c
        OPTIONAL MATCH (u:Unit {id: $unit})
        FOREACH (_ IN CASE WHEN u IS NULL THEN [] ELSE [1] END | CREATE (c)-[:ON]->(u))
        WITH c
        OPTIONAL MATCH (s:Store {id: $site})
        FOREACH (_ IN CASE WHEN s IS NULL OR $unit IS NOT NULL THEN [] ELSE [1] END | CREATE (c)-[:ON]->(s))
        """, {"ch": ch, "ev": ev, "op": op, "params": pj, "source": source, "at": at.isoformat(),
              "cstatus": change_status, "verdict": verdict, "status": status, "headline": headline,
              "detail": detail_json, "seq": seal.get("seq"), "prev": seal.get("prev_hash"),
              "hash": seal.get("hash"), "person": person, "unit": unit, "site": site})
    if cites:
        conn.execute("""
            MATCH (e:Evaluation {id: $ev}) UNWIND $ids AS cid
            MATCH (n) WHERE n.id = cid OR ((n:Product OR n:Category OR n:Role) AND n.name = cid)
            MERGE (e)-[:CITES]->(n)
            """, {"ev": ev, "ids": sorted(set(cites))})
    if apply_props and unit:
        conn.execute("MATCH (u:Unit {id: $unit}) SET u += $props", {"unit": unit, "props": apply_props})
    if incident:
        from datetime import timedelta
        conn.execute("""
            MERGE (i:Incident {id: $iid}) ON CREATE SET i.pattern = $pattern, i.opened_at = datetime($at), i.status = 'open'
            WITH i MATCH (c:Change {op: $op, params: $params}) WHERE c.at >= datetime($since)
            MERGE (c)-[:PART_OF]->(i)
            """, {"iid": incident, "pattern": f"{op} {pj}", "at": at.isoformat(), "op": op, "params": pj,
                  "since": (at - timedelta(minutes=FLEET_WINDOW_MIN)).isoformat()})
    if audit and seal["seq"] % audit_mod.CHECKPOINT_EVERY == 0:
        cp = audit.checkpoint(at.isoformat())
        conn.execute("CREATE (:Checkpoint {seq: $seq, head_hash: $h, at: $at})",
                     {"seq": cp["seq"], "h": cp["head_hash"], "at": cp["at"]})
    return ev


def record(conn, d: Decision, *, applied: bool, audit=None, change_status: str | None = None) -> str:
    """Write the Change and its Evaluation. An applied change is refused if the graph changed since the decision
    was made. A change that was not applied changes no state, so it is recorded as decided (`change_status`
    overrides the Change's status, e.g. 'undone')."""
    p = d.proposal
    conn.autocommit = False
    try:
        rev = _rows(conn, Q_REV)[0]["rev"]
        if applied and rev != d.rev:
            raise StaleDecision(f"graph revision moved {d.rev} -> {rev}; decide again")
        incident = None
        if any(c.id == "C6" and c.outcome == "RED" for c in d.checks):
            import hashlib
            incident = "INC-" + hashlib.sha1(f"{p.op}{json.dumps(p.params, sort_keys=True)}".encode()).hexdigest()[:8]
        props = {k: v for k, v in p.params.items() if isinstance(v, (int, float))} if applied else None
        ev = write_evaluation(
            conn, audit, verdict=d.verdict, status=d.status, headline=d.headline, detail=d.to_dict(), at=p.at,
            op=p.op, params=p.params, source=p.source,
            change_status=change_status or ("applied" if applied else d.verdict.lower()),
            person=p.person, unit=p.unit, site=p.site,
            cites=[n for c in d.checks for path in c.paths for n in path], apply_props=props, incident=incident)
        if applied:
            if p.op == "restore_config":
                _apply_restore(conn, p)
            conn.execute("MATCH (m:Meta {id: 'graph'}) SET m.rev = m.rev + 1")
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.autocommit = True
    d.evaluation_id = ev
    return ev


Q_ANY_AUTHORITY = """
MATCH (st:Store {id: $site})
MATCH p = (a:Person {id: $person})-[:DELEGATED_BY*0..1]->(pr:Person)-[:HAS_ROLE]->(:Role)-[:MAY_CHANGE]->(st)
WHERE all(d IN relationships(p) WHERE type(d) <> 'DELEGATED_BY' OR d.until >= date($today))
  AND (NOT EXISTS { (pr)-[:ASSIGNED_TO]->() } OR EXISTS { (pr)-[:ASSIGNED_TO]->(st) })
RETURN [n IN nodes(p) | coalesce(n.id, n.name)] AS path
LIMIT 1
"""


class NotApproved(Exception):
    pass


def approvers_needed(d: Decision) -> int:
    """HOLD for timing or margins: one approver. RED operations and break-glass over a BLOCK: two."""
    if d.verdict == "BLOCK":
        return 2
    return 2 if any("two approvers" in c.reason for c in d.checks) else 1


# Operations no approval can push through: they write a controller without naming a unit, so the per-unit
# checks (contents, field ranges, state) never ran, and break-glass would override checks that didn't happen.
NO_BREAK_GLASS = {
    "debug_modbus_tool": "the raw Modbus tool writes a register without the unit's own checks (contents, field "
                         "ranges, state), and approvals can't supply them. Send the change through the unit's route",
}


def approve(conn, d: Decision, approver: str, reason: str, at: datetime) -> dict:
    """Add one approval to a held or blocked decision. Returns {"approvals", "needed", "complete"}."""
    p = d.proposal
    needed = approvers_needed(d)
    if d.verdict == "ALLOW":
        raise NotApproved("nothing to approve: the change was allowed")
    if p.op in NO_BREAK_GLASS:
        raise NotApproved(NO_BREAK_GLASS[p.op])
    if any(c.id == "C7" and c.outcome == "RED" for c in d.checks):
        raise NotApproved("firmware must pass the update gate first; approvals can't supply its checks (signer, "
                          "published release, image hash, staged rollout, stock)")
    if d.verdict == "BLOCK" and not reason.strip():
        raise NotApproved("break-glass needs a written reason")
    if any(c.id == "C5" and c.outcome == "RED" for c in d.checks):
        # break-glass overrides a safety verdict, never missing authority: approvers would otherwise lend
        # their authority to a requester who has none (an outsider, a stolen login, an expired delegation)
        raise NotApproved(f"{p.person} has no authority for {p.op} at {p.site}; approvals can't supply it. "
                          "A person with authority must submit the change themselves")
    requester_chain = {n for c in d.checks if c.id == "C5" for path in c.paths for n in path[:-2]} | {p.person}
    if approver in requester_chain:
        raise NotApproved(f"{approver} is on the requester's own authority path and can't approve it")
    path = _rows(conn, Q_ANY_AUTHORITY, site=p.site, person=approver, today=at.date().isoformat())
    if not path:
        raise NotApproved(f"{approver} has no authority path to {p.site} (agents can't approve)")
    path = path[0]["path"]
    prior = _rows(conn, "MATCH (a:Approval)-[:APPROVES]->(:Evaluation {id: $ev}) RETURN a.by AS by, a.path AS path",
                  ev=d.evaluation_id)
    for a in prior:
        if a["by"] == approver:
            raise NotApproved(f"{approver} has already approved")
        shared = set(json.loads(a["path"])[:-1]) & set(path[:-1])
        if shared:
            raise NotApproved(f"not independent: {approver} and {a['by']} both reach {p.site} through "
                              f"{', '.join(sorted(shared))}")
    n = len(prior) + 1
    conn.execute("""
        MATCH (e:Evaluation {id: $ev}), (pe:Person {id: $by})
        CREATE (a:Approval {id: $id, by: $by, reason: $reason, at: datetime($at), path: $path})
        CREATE (a)-[:APPROVES]->(e), (a)-[:BY]->(pe)
        """, {"ev": d.evaluation_id, "by": approver, "id": f"AP-{d.evaluation_id}-{n}", "reason": reason,
              "at": at.isoformat(), "path": json.dumps(path)})
    return {"approvals": n, "needed": needed, "complete": n >= needed, "path": path}


def apply_approved(conn, d: Decision, audit, at: datetime) -> str:
    """Record that an approved (or break-glass) change was applied. Refuses if the graph moved since."""
    p = d.proposal
    conn.autocommit = False
    try:
        rev = _rows(conn, Q_REV)[0]["rev"]
        if rev != d.rev:
            raise StaleDecision(f"graph revision moved {d.rev} -> {rev} since the decision; submit it again")
        kind = "BREAK_GLASS" if d.verdict == "BLOCK" else "APPROVED"
        by = [r["by"] for r in _rows(conn, "MATCH (a:Approval)-[:APPROVES]->(:Evaluation {id: $ev}) "
                                           "RETURN a.by AS by ORDER BY a.id", ev=d.evaluation_id)]
        props = {k: v for k, v in p.params.items() if isinstance(v, (int, float))}
        ev = write_evaluation(conn, audit, verdict=kind, status="COMPLETE",
                              headline=f"{d.verdict} on {d.evaluation_id} overridden by {' + '.join(by)}",
                              detail={"original": d.evaluation_id, "approvers": by, "decision": d.to_dict()},
                              at=at, op=p.op, params=p.params, source=p.source, change_status="applied",
                              person=p.person, unit=p.unit, site=p.site, cites=by + [d.evaluation_id],
                              apply_props=props)
        if p.op == "restore_config":
            _apply_restore(conn, p)
        conn.execute("MATCH (:Evaluation {id: $ev})-[:OF]->(c:Change) SET c.status = 'approved' "
                     "WITH 1 AS x MATCH (m:Meta {id: 'graph'}) SET m.rev = m.rev + 1", {"ev": d.evaluation_id})
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.autocommit = True
    return ev


Q_PRODUCT_LIMITS = """
MATCH (st:Store)-[:HAS_RACK]->(:Rack)-[:COOLS]->(:Unit {id: $unit})
MATCH (p:Product {name: $product})-[:IN]->(c:Category)-[:REQUIRES]->(q:Requirement)-[:APPLIES_IN]->(:Jurisdiction)
      <-[:IN_COUNTRY]-(st)
RETURN q.id AS requirement, c.name AS category, q.min_c AS min_c, q.max_c AS max_c, q.tol_c AS tol_c,
       q.max_excursion_min AS max_excursion_min, q.source AS source
"""


def _band(rows) -> tuple[float, float] | None:
    """The temperature band every batch in `rows` tolerates (None for no requirement at all)."""
    if not rows:
        return None
    return max(r["min_c"] for r in rows), min(r["max_c"] + (r["tol_c"] or 0.0) for r in rows)


def loosens(conn, unit: str, remove: list[str], add: dict | None) -> bool:
    """Would removing these batches widen the band the unit's contents allow?"""
    rows = contents(conn, unit)
    added = _rows(conn, Q_PRODUCT_LIMITS, unit=unit, product=add["product"]) if add else []
    if not any(r["batch"] in remove for r in rows):
        return False
    before = _band(rows + added)
    after = _band([r for r in rows if r["batch"] not in remove] + added)
    return after is None or after[0] < before[0] or after[1] > before[1]


def restock(conn, unit: str, *, remove: list[str], add: dict | None, person: str, at: datetime,
            audit=None) -> list[str]:
    """An inventory change is itself a change to what ColdGuard protects: record it and bump the revision.

    One record can only make a unit stricter. New stock counts at once; a removal that would widen the band the
    unit's contents allow (red cells out, drinks in) is only marked as leaving, and the batch keeps protecting
    the unit until a second person confirms it (`confirm_removal`). Returns the batches left pending."""
    pending = remove if loosens(conn, unit, remove, add) else []
    conn.autocommit = False
    try:
        if pending:
            conn.execute("""
                MATCH (u:Unit {id: $unit})-[h:HOLDS]->(b:Batch) WHERE b.id IN $remove
                SET h.leaving_by = $person, h.leaving_at = datetime($at)
                """, {"unit": unit, "remove": pending, "person": person, "at": at.isoformat()})
        else:
            conn.execute("""
                MATCH (u:Unit {id: $unit})-[h:HOLDS]->(b:Batch) WHERE b.id IN $remove
                DELETE h CREATE (u)-[:HELD {until: datetime($at)}]->(b)
                """, {"unit": unit, "remove": remove, "at": at.isoformat()})
        if add:
            conn.execute("""
                MATCH (u:Unit {id: $unit}), (p:Product {name: $product})
                CREATE (u)-[:HOLDS]->(:Batch {id: $id, qty: $qty, qty_unit: $qty_unit, value_eur: $value})-[:OF]->(p)
                """, {"unit": unit, **add})
        _record(conn, unit, person, at, "restock",
                {"remove": remove, "add": add["id"] if add else None, "pending": pending}, audit)
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.autocommit = True
    return pending


Q_UNIT_SITE = "MATCH (st:Store)-[:HAS_RACK]->(:Rack)-[:COOLS]->(u:Unit {id: $unit}) RETURN st.id AS site"


def confirm_removal(conn, unit: str, *, person: str, at: datetime, audit=None) -> list[str]:
    """A second person confirms the stock reported as leaving `unit` has left. The confirmer must not be the
    reporter, nor reach the store through the reporter (independent authority path). Returns the batches removed."""
    rows = [r for r in contents(conn, unit) if r.get("leaving_by")]
    if not rows:
        raise NotApproved(f"no stock is waiting to leave {unit}")
    site = _rows(conn, Q_UNIT_SITE, unit=unit)[0]["site"]
    path = _rows(conn, Q_ANY_AUTHORITY, site=site, person=person, today=at.date().isoformat())
    if not path:
        raise NotApproved(f"{person} has no authority at {site}")
    reporters = {r["leaving_by"] for r in rows}
    if reporters & set(path[0]["path"]):
        raise NotApproved(f"{person} is not independent of {', '.join(sorted(reporters))}, who reported it")
    gone = [r["batch"] for r in rows]
    conn.autocommit = False
    try:
        conn.execute("""
            MATCH (u:Unit {id: $unit})-[h:HOLDS]->(b:Batch) WHERE b.id IN $gone
            DELETE h CREATE (u)-[:HELD {until: datetime($at), confirmed_by: $person}]->(b)
            """, {"unit": unit, "gone": gone, "at": at.isoformat(), "person": person})
        _record(conn, unit, person, at, "confirm_removal", {"batches": gone}, audit)
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.autocommit = True
    return gone


def _record(conn, unit: str, person: str, at: datetime, op: str, params: dict, audit=None) -> None:
    """Record an inventory change. With an audit chain it is sealed into the same keyed chain as the decisions,
    so deleting or editing a stock record shows up in verify-audit like a deleted decision."""
    _rows(conn, Q_REV)
    _, ch = _next_ids(conn)
    entry = {"id": ch, "verdict": "RECORDED", "status": "applied", "headline": f"{op} on {unit} by {person}",
             "detail": json.dumps(params, sort_keys=True), "at": at.isoformat()}
    seal = audit.seal(entry) if audit else {}
    conn.execute("MATCH (m:Meta {id: 'graph'}) SET m.rev = m.rev + 1 "
                 "WITH m MATCH (u:Unit {id: $unit}), (pe:Person {id: $person}) "
                 "CREATE (c:Change {id: $ch, op: $op, source: 'inventory', "
                 "at: datetime($at), status: 'applied', params: $params, verdict: $verdict, headline: $headline, "
                 "detail: $detail, at_iso: $at, seq: $seq, prev_hash: $prev, hash: $hash})-[:ON]->(u), (c)-[:BY]->(pe)",
                 {"unit": unit, "person": person, "at": at.isoformat(), "ch": ch, "op": op,
                  "params": json.dumps(params), "verdict": entry["verdict"], "headline": entry["headline"],
                  "detail": entry["detail"], "seq": seal.get("seq"), "prev": seal.get("prev_hash"),
                  "hash": seal.get("hash")})
