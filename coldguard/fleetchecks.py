"""Fleet-level checks: C7 update gate, C8 exposure triage, C11 policy-weakening check.

C7  A signed vendor update says *who* sent it, not *what it endangers*. It must also be a release the vendor
    published, with the published image hash, not a silent downgrade, and leave every controller a fallback
    image. The gate follows
    Update -> SETS params -> ControllerModel -> Controllers -> Units -> Batches -> Requirements,
    runs the same contents check on every unit it would reach, and enforces a staged rollout
    (one store, then 5%, then all).
C8  Rank supervisors by what an attacker could reach through them: exposure (internet, default
    credentials, a route around the gateway) times what sits behind them (criticality and value).
C11 A proposed policy file is compared with the live graph: operation risk levels and temperature requirements
    always; role permissions, roles, site assignments, delegations, AI agents, controller allow-lists, state
    transitions, maintenance windows and independent sensors when the file states or declares them (a declared
    kind is compared even when empty; the rest are reported as to be left unchanged). Anything that removes or
    widens a protection is a weakening, and the file is held (HOLD). Our rule for a weakening is two approvers with
    independent authority paths; that sign-off is built for ColdGuard's own releases (guardupdate.py), not yet for
    policy files, so for them the HOLD is a report.
"""

from __future__ import annotations

import json
import shutil
import tempfile
from datetime import datetime
from pathlib import Path

from coldguard import decide as core
from coldguard import graphio
from coldguard.protocols.registers import BY_NAME
from coldguard.sim.emulator import make_controller

STAGES = ["canary", "5pct", "all"]
CRITICAL = {"blood_red_cells": 3, "blood_plasma": 3, "blood_platelets": 3, "vaccine": 3, "insulin": 3}

Q_BLAST = """
MATCH (cm:ControllerModel) WHERE cm.name IN $models
MATCH (cm)<-[:IS_MODEL]-(:Controller)-[:CONTROLS]->(u:Unit)<-[:COOLS]-(:Rack)<-[:HAS_RACK]-(st:Store)
RETURN u.id AS unit, u.kind AS kind, u.setpoint_c AS setpoint_c, st.id AS site, cm.name AS model
ORDER BY site, unit
"""
Q_SIGNER = "MATCH (p:Person {id: $p})-[:WORKS_FOR]->(v:Vendor {name: $v}) RETURN p.id AS id"
Q_RELEASE = """
MATCH (:Vendor {name: $vendor})-[:PUBLISHED]->(r:Version {version: $version})-[:FOR_MODEL]->(cm:ControllerModel)
WHERE cm.name IN $models RETURN cm.name AS model, r.id AS id, r.sha256 AS sha256
"""
Q_FIRMWARE = """
MATCH (cm:ControllerModel)<-[:IS_MODEL]-(ctl:Controller)-[:CONTROLS]->(u:Unit)<-[:COOLS]-(:Rack)<-[:HAS_RACK]-(st:Store)
WHERE cm.name IN $models
OPTIONAL MATCH (ctl)-[:RUNS]->(run:Version)
OPTIONAL MATCH (ctl)-[:HAS_FALLBACK]->(fb:Version)
RETURN ctl.id AS controller, u.id AS unit, st.id AS site, coalesce(ctl.dual_bank, false) AS dual_bank,
       run.version AS running, fb.version AS fallback
ORDER BY controller
"""


def _v(version: str) -> tuple:
    return tuple(int(x) for x in str(version).split(".") if x.isdigit())


def _firmware(conn, update: dict, in_stage_sites, stage) -> tuple[list, list, list, list]:
    """Firmware rules: a published version, the right image hash, no silent downgrade, and a
    lifeboat. Returns (block reasons, hold reasons, notes, controllers in stage)."""
    block, hold, notes = [], [], []
    rel = {r["model"]: r for r in conn.execute(Q_RELEASE, {"vendor": update["vendor"], "version": str(update.get("version")),
                                                           "models": update["targets"]}).fetchall()}
    missing = [m for m in update["targets"] if m not in rel]
    if missing:
        block.append(f"version {update.get('version')} is not a release {update['vendor']} published for {', '.join(missing)}")
    claimed = update.get("image_sha256")
    if claimed:
        bad = [m for m, r in rel.items() if r["sha256"] != claimed]
        if bad:
            block.append(f"image hash {claimed[:12]}... does not match the published release for {', '.join(bad)} "
                         "(tampered or wrong image)")
    elif rel:
        notes.append("no image hash supplied: only the version was checked against the published release; the image "
                     "itself was not checked")
    ctls = [c for c in conn.execute(Q_FIRMWARE, {"models": update["targets"]}).fetchall()
            if stage == "all" or c["site"] in in_stage_sites]
    new = _v(update.get("version", "0"))
    for c in ctls:
        if c["running"] and _v(c["running"]) > new:
            if not update.get("rollback"):
                block.append(f"{c['controller']} runs {c['running']}: installing {update.get('version')} is a downgrade "
                             "(set rollback only to return to the fallback image)")
            elif c["fallback"] != update.get("version"):
                block.append(f"rollback to {update.get('version')} but {c['controller']}'s fallback image is "
                             f"{c['fallback'] or 'none'}")
    no_boat = [c["controller"] for c in ctls if not c["dual_bank"] and c["running"] != update.get("version")]
    if no_boat:
        hold.append(f"no lifeboat: {', '.join(no_boat[:4])}{' ...' if len(no_boat) > 4 else ''} would have no "
                    "fallback image after installing (single-bank); held for a reviewed, on-site install")
    return block, hold, notes, ctls
Q_STAGES = "MATCH (:Update {id: $id})-[r:ROLLED_OUT_TO]->(st:Store) RETURN r.stage AS stage, st.id AS site"


# ---- C7 ----------------------------------------------------------------------------------------------
def assess_update(conn, update: dict, *, at: datetime, audit=None, record: bool = True) -> dict:
    """update = {id, version, vendor, signed_by, targets: [model], sets: {param: value}, stage, stores: [site]}"""
    sets, stage, stores = update.get("sets", {}), update["stage"], update.get("stores", [])
    reasons, units_out = [], []
    verdict = "ALLOW"

    if not conn.execute(Q_SIGNER, {"p": update["signed_by"], "v": update["vendor"]}).fetchall():
        verdict = "BLOCK"
        reasons.append(f"signer {update['signed_by']} does not work for {update['vendor']} in the graph")
    unknown = [k for k in sets if k not in BY_NAME or BY_NAME[k].operation is None]
    if unknown:
        verdict = "BLOCK"
        reasons.append(f"unknown parameters {unknown}")

    done = conn.execute(Q_STAGES, {"id": update["id"]}).fetchall()
    done_stages = {r["stage"] for r in done}
    if stage not in STAGES:
        verdict = "BLOCK"
        reasons.append(f"unknown stage {stage}")
    else:
        missing = [s for s in STAGES[:STAGES.index(stage)] if s not in done_stages]
        if missing:
            verdict = "BLOCK"
            reasons.append(f"staged rollout: {', '.join(missing)} must come before {stage}")
        if stage == "canary" and len(stores) != 1:
            verdict = "BLOCK"
            reasons.append("the canary stage is exactly one store")

    fw_block, fw_hold, fw_notes, fw_ctls = _firmware(conn, update, stores, stage)
    if fw_block:
        verdict = "BLOCK"
        reasons += fw_block

    blast = conn.execute(Q_BLAST, {"models": update["targets"]}).fetchall()
    in_stage = [u for u in blast if stage == "all" or u["site"] in stores]
    by_op: dict[str, dict] = {}
    for k, v in sets.items():
        if k in BY_NAME and BY_NAME[k].operation:
            by_op.setdefault(BY_NAME[k].operation, {})[k] = float(v)
    batches, value = set(), 0
    for u in blast:
        rows = core.contents(conn, u["unit"])
        batches |= {r["batch"] for r in rows}
        value += sum(r["value_eur"] or 0 for r in rows)
    for u in in_stage:
        current = make_controller({"unit_id": u["unit"], "address": 0, "kind": u["kind"], "model": u["model"],
                                   "setpoint_c": u["setpoint_c"]}).cfg
        for op, params in by_op.items():
            d = core.decide(conn, core.Proposal(update["signed_by"], op, u["site"], u["unit"], params, at, "update"),
                            current=current, ablate=frozenset({"authority", "window", "fleet"}))
            units_out.append({"unit": u["unit"], "site": u["site"], "op": op, "verdict": d.verdict,
                              "headline": d.headline,
                              "paths": [p for c in d.checks if c.outcome == "RED" for p in c.paths]})
    harmed = [u for u in units_out if u["verdict"] == "BLOCK"]
    if harmed:
        verdict = "BLOCK"
        reasons.append(f"would harm stock on {len(harmed)} unit(s): " + "; ".join(
            f"{u['unit']} ({u['headline']})" for u in harmed[:3]))
    elif verdict == "ALLOW" and by_op:
        verdict = "HOLD"
        reasons.append(f"changes safety parameters ({', '.join(sorted(sets))}); held for review before {stage}")
    if verdict == "ALLOW" and fw_hold:
        verdict = "HOLD"
    if verdict != "BLOCK":
        reasons += fw_hold

    sites = sorted({u["site"] for u in blast})
    result = {"update": update["id"], "verdict": verdict, "stage": stage,
              "headline": "; ".join(reasons) or f"no safety parameters changed; {stage} rollout allowed",
              "notes": fw_notes, "controllers": [c["controller"] for c in fw_ctls],
              "blast_radius": {"sites": sites, "units": [u["unit"] for u in blast], "batches": sorted(batches),
                               "value_eur": value}, "units": units_out}
    if record:
        _record_update(conn, update, result, at, audit)
    return result


def _record_update(conn, update, result, at, audit) -> None:
    conn.autocommit = False
    try:
        conn.execute("""
            MERGE (up:Update {id: $id}) SET up.version = $version, up.signed_by = $signer, up.sets = $sets
            WITH up MATCH (v:Vendor {name: $vendor}) MERGE (up)-[:FROM]->(v)
            WITH up UNWIND $targets AS t MATCH (cm:ControllerModel {name: t}) MERGE (up)-[:TARGETS]->(cm)
            """, {"id": update["id"], "version": update.get("version"), "signer": update["signed_by"],
                  "sets": json.dumps(update.get("sets", {}), sort_keys=True), "vendor": update["vendor"],
                  "targets": update["targets"]})
        cites = [n for u in result["units"] for p in u["paths"] for n in p] + [update["id"]]
        core.write_evaluation(conn, audit, verdict=result["verdict"], status="COMPLETE", headline=result["headline"],
                              detail=result, at=at, op="firmware_update", params={"update": update["id"],
                              "stage": update["stage"], "stores": update.get("stores", [])}, source="vendor",
                              change_status="applied" if result["verdict"] == "ALLOW" else result["verdict"].lower(),
                              person=update["signed_by"], unit=None, site=None, cites=cites)
        if result["verdict"] == "ALLOW":
            # install: the new image runs; a dual-bank controller keeps the old one as its fallback
            conn.execute("""
                UNWIND $ctls AS cid
                MATCH (ctl:Controller {id: cid})-[:IS_MODEL]->(cm:ControllerModel)
                MATCH (new:Version {product: cm.name, version: $version})
                OPTIONAL MATCH (ctl)-[run:RUNS]->(old:Version)
                OPTIONAL MATCH (ctl)-[fb:HAS_FALLBACK]->(:Version)
                WITH ctl, new, old, run, fb WHERE old IS NULL OR old <> new
                DELETE run, fb
                CREATE (ctl)-[:RUNS]->(new)
                SET ctl.firmware = new.version
                FOREACH (_ IN CASE WHEN ctl.dual_bank AND old IS NOT NULL THEN [1] ELSE [] END |
                         CREATE (ctl)-[:HAS_FALLBACK]->(old))
                """, {"ctls": result.get("controllers", []), "version": str(update.get("version"))})
            conn.execute("""
                MATCH (up:Update {id: $id}) UNWIND $stores AS s MATCH (st:Store {id: s})
                CREATE (up)-[:ROLLED_OUT_TO {stage: $stage, at: datetime($at)}]->(st)
                """, {"id": update["id"], "stage": update["stage"], "at": at.isoformat(),
                      "stores": update.get("stores", []) if update["stage"] != "all" else
                      [r["id"] for r in conn.execute("MATCH (s:Store) RETURN s.id AS id").fetchall()]})
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.autocommit = True


# ---- C8 ----------------------------------------------------------------------------------------------
def triage(conn) -> list[dict]:
    sups = conn.execute("""
        MATCH (sup:Supervisor)-[:SUPERVISES]->(st:Store)
        OPTIONAL MATCH (st)-[:HAS_RACK]->(:Rack)-[:COOLS]->(u:Unit)-[:HOLDS]->(b:Batch)-[:OF]->(:Product)-[:IN]->(c:Category)
        RETURN sup.id AS supervisor, st.id AS site, st.name AS name, sup.internet_exposed AS exposed,
               sup.default_creds AS default_creds, count(DISTINCT u) AS units, sum(b.value_eur) AS value_eur,
               collect(DISTINCT c.name) AS categories
        """).fetchall()
    out = []
    for s in sups:
        bypass = conn.execute(core.Q_BYPASS, {"target": s["supervisor"]}).fetchall()
        reasons = (["internet-exposed"] if s["exposed"] else []) + (["default credentials"] if s["default_creds"] else [])
        if bypass:
            reasons.append("route around the gateway: " + " -> ".join(bypass[0]["path"]))
        crit = max([CRITICAL.get(c, 1) for c in s["categories"]] or [0])
        out.append({**s, "reasons": reasons, "criticality": crit, "score": len(reasons) * crit * (1 + (s["value_eur"] or 0) / 10000)})
    return sorted(out, key=lambda r: (-r["score"], -r["criticality"], -(r["value_eur"] or 0)))


# ---- C11 ---------------------------------------------------------------------------------------------
RISK_ORDER = {"GREEN": 0, "AMBER": 1, "RED": 2}


def _policy(conn) -> tuple[dict, dict]:
    ops = {r["name"]: r["risk"] for r in conn.execute("MATCH (o:Operation) RETURN o.name AS name, o.risk AS risk").fetchall()}
    reqs = {r["id"]: r for r in conn.execute(
        "MATCH (c:Category)-[:REQUIRES]->(q:Requirement) OPTIONAL MATCH (q)-[:APPLIES_IN]->(j:Jurisdiction) "
        "RETURN q.id AS id, c.name AS category, q.min_c AS min_c, q.max_c AS max_c, q.tol_c AS tol_c, "
        "q.max_excursion_min AS max_excursion_min, collect(j.code) AS countries").fetchall()}
    return ops, reqs


DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
NO_END = "no end date"


def _until(v) -> str:
    """A delegation's end as an ISO date string. A missing end is read as no end, the widest reading."""
    return NO_END if v is None else (v.isoformat() if hasattr(v, "isoformat") else str(v))


def _later(a: str, b: str) -> bool:
    return a != b and (b == NO_END or (a != NO_END and b > a))


def _window_minutes(days, start, end) -> set:
    """The minutes of the week a window covers, read the way `decide._window` reads it."""
    if not isinstance(start, str) or not isinstance(end, str):
        start, end = "00:00", "24:00"                       # an unreadable window is read as covering the whole day
    mins = [m for m in range(1440) if start <= f"{m // 60:02d}:{m % 60:02d}" < end]
    return {(d, m) for d in DAYS if days is not None and d in days for m in mins}


def _authority(conn) -> dict:
    """The facts that decide who may change what, where and when (decide.Q_AUTHORITY, Q_OP, Q_STATE, Q_WINDOWS)
    and which units an independent sensor watches."""
    def q(text):
        return conn.execute(text).fetchall()
    f = {
        "role permissions": {(r["role"], r["site"], op) for r in q(
            "MATCH (r:Role)-[m:MAY_CHANGE]->(s) RETURN r.name AS role, coalesce(s.id, s.name) AS site, m.ops AS ops")
            for op in (r["ops"] or [])},
        "roles": {(r["p"], r["role"]) for r in q(
            "MATCH (p)-[:HAS_ROLE]->(r:Role) RETURN coalesce(p.id, p.name) AS p, r.name AS role")},
        "site assignments": {(r["p"], r["s"]) for r in q(
            "MATCH (p)-[:ASSIGNED_TO]->(s) RETURN coalesce(p.id, p.name) AS p, coalesce(s.id, s.name) AS s")},
        "delegations": {(r["a"], r["b"]): _until(r["until"]) for r in q(
            "MATCH (a)-[d:DELEGATED_BY]->(b) RETURN coalesce(a.id, a.name) AS a, coalesce(b.id, b.name) AS b, "
            "d.until AS until")},
        "agents": {(r["a"], r["p"]): (_until(r["until"]), frozenset(r["ops"] or [])) for r in q(
            "MATCH (a)-[d:ACTS_FOR]->(p) RETURN coalesce(a.id, a.name) AS a, coalesce(p.id, p.name) AS p, "
            "d.until AS until, d.ops AS ops")},
        "controller allow-lists": {(r["op"], r["model"]) for r in q(
            "MATCH (o:Operation)-[:ALLOWED_FOR]->(cm) RETURN o.name AS op, cm.name AS model")},
        "state transitions": {},
        "maintenance windows": {},
        "independent sensors": {(r["u"], r["s"]) for r in q(
            "MATCH (u)-[:MONITORED_BY]->(s) RETURN coalesce(u.id, u.name) AS u, coalesce(s.id, s.name) AS s")},
    }
    for r in q("MATCH (a)-[t:CAN_GO_TO]->(b) RETURN a.name AS a, b.name AS b, t.min_interval_min AS wait"):
        key, wait = (r["a"], r["b"]), r["wait"] or 0         # the shortest wait between two states is the one that counts
        f["state transitions"][key] = min(wait, f["state transitions"].get(key, wait))
    for r in q("MATCH (s)-[:HAS_WINDOW]->(w) RETURN coalesce(s.id, s.name) AS s, w.days AS days, w.start AS start, "
               "w.end AS end"):
        f["maintenance windows"].setdefault(r["s"], set()).update(_window_minutes(r["days"], r["start"], r["end"]))
    return f


def _compare_authority(old: dict, new: dict, weaker: list, tighter: list) -> None:
    """More reach is weaker: another operation for a role, a role for a person, a person no longer tied to a site
    or tied to another one, a longer or new delegation, more operations for an agent, an operation allowed on
    another controller model, a new state transition or a shorter wait, more maintenance-window time, and a unit
    no longer watched by an independent sensor. The opposite of each is a tightening."""
    def sets(kind, more, less):
        for x in sorted(new[kind] - old[kind], key=str):
            weaker.append(more(*x))
        for x in sorted(old[kind] - new[kind], key=str):
            tighter.append(less(*x))

    if "role permissions" in new:
        sets("role permissions", lambda r, s, op: f"role {r} may now {op} at {s}",
             lambda r, s, op: f"role {r} may no longer {op} at {s}")
    if "roles" in new:
        sets("roles", lambda p, r: f"{p} given role {r}", lambda p, r: f"{p} no longer has role {r}")
    if "site assignments" in new:
        # decide.Q_AUTHORITY: a person with no ASSIGNED_TO may act at every store their role reaches
        was, now = {}, {}
        for p, s in old["site assignments"]:
            was.setdefault(p, set()).add(s)
        for p, s in new["site assignments"]:
            now.setdefault(p, set()).add(s)
        for p in sorted(set(was) | set(now), key=str):
            a, b = was.get(p, set()), now.get(p, set())
            if a and not b:
                weaker.append(f"{p} no longer tied to a site: may act wherever their role reaches")
            elif b and not a:
                tighter.append(f"{p} now tied to {', '.join(map(str, sorted(b, key=str)))}")
            else:
                weaker += [f"{p} assigned to {s} as well" for s in sorted(b - a, key=str)]
                tighter += [f"{p} no longer assigned to {s}" for s in sorted(a - b, key=str)]
    if "delegations" in new:
        o, n = old["delegations"], new["delegations"]
        for k in sorted(set(o) | set(n), key=str):
            (a, b), u0, u1 = k, o.get(k), n.get(k)
            if u0 is None:
                weaker.append(f"new delegation: {a} acts for {b} until {u1}")
            elif u1 is None:
                tighter.append(f"delegation {a} -> {b} removed")
            elif _later(u0, u1):
                weaker.append(f"delegation {a} -> {b} extended {u0} -> {u1}")
            elif u0 != u1:
                tighter.append(f"delegation {a} -> {b} shortened {u0} -> {u1}")
    if "agents" in new:
        o, n = old["agents"], new["agents"]
        for k in sorted(set(o) | set(n), key=str):
            (a, p), x0, x1 = k, o.get(k), n.get(k)
            if x0 is None:
                weaker.append(f"new: {a} acts for {p} until {x1[0]}, may {', '.join(map(str, sorted(x1[1], key=str))) or 'nothing'}")
                continue
            if x1 is None:
                tighter.append(f"{a} no longer acts for {p}")
                continue
            if _later(x0[0], x1[0]):
                weaker.append(f"{a} acting for {p} extended {x0[0]} -> {x1[0]}")
            elif x0[0] != x1[0]:
                tighter.append(f"{a} acting for {p} shortened {x0[0]} -> {x1[0]}")
            weaker += [f"{a} acting for {p} may now {op}" for op in sorted(x1[1] - x0[1], key=str)]
            tighter += [f"{a} acting for {p} may no longer {op}" for op in sorted(x0[1] - x1[1], key=str)]
    if "controller allow-lists" in new:
        sets("controller allow-lists", lambda op, m: f"{op} now allowed on {m}",
             lambda op, m: f"{op} no longer allowed on {m}")
    if "state transitions" in new:
        o, n = old["state transitions"], new["state transitions"]
        for k in sorted(set(o) | set(n), key=str):
            (a, b), w0, w1 = k, o.get(k), n.get(k)
            if w0 is None:
                weaker.append(f"new state transition {a} -> {b}")
            elif w1 is None:
                tighter.append(f"state transition {a} -> {b} removed")
            elif w1 < w0:
                weaker.append(f"wait before {a} -> {b} cut {w0} -> {w1} min")
            elif w1 > w0:
                tighter.append(f"wait before {a} -> {b} raised {w0} -> {w1} min")
    if "maintenance windows" in new:
        o, n = old["maintenance windows"], new["maintenance windows"]
        for s in sorted(set(o) | set(n), key=str):
            more, less = len(n.get(s, set()) - o.get(s, set())), len(o.get(s, set()) - n.get(s, set()))
            if more:
                weaker.append(f"{s} maintenance windows cover {more} more min a week")
            if less:
                tighter.append(f"{s} maintenance windows cover {less} fewer min a week")
    if "independent sensors" in new:                         # here less is weaker: a unit no longer watched
        o, n = old["independent sensors"], new["independent sensors"]
        weaker += [f"independent sensor {s} removed from {u}" for u, s in sorted(o - n, key=str)]
        tighter += [f"independent sensor {s} added on {u}" for u, s in sorted(n - o, key=str)]


def policy_check(conn, proposed_policy: str) -> dict:
    """Compare a proposed policy file with the live graph. Operation risks and category requirements (with the
    countries each applies in) are always compared. Each kind of authority fact (role permissions, roles, site assignments, delegations, agents,
    controller allow-lists, state transitions, maintenance windows, independent sensors) is compared when the file
    states at least one fact of that kind, or declares the kind in (:PolicyScope {states: [...]}): a declared kind
    with no facts is compared as empty, so a file can remove every site assignment or sensor and be judged for it.
    A kind neither stated nor declared is listed in "unchanged": whatever applies the file must leave those facts
    as they are (outside review, Dec 9). This judges a proposed file: it doesn't watch direct edits to the live
    graph."""
    tmp = Path(tempfile.mkdtemp(prefix="coldguard-policy-"))
    try:
        new = graphio.connect(tmp / "p")
        graphio.run_file(new, graphio.PKG / "schema.cypher")
        graphio.run_script(new, proposed_policy)
        new.commit()
        new_ops, new_reqs = _policy(new)
        found = _authority(new)
        declared = {r["k"] for r in new.execute(
            "MATCH (s:PolicyScope) UNWIND s.states AS k RETURN DISTINCT k AS k").fetchall()}
        stated = {k: v for k, v in found.items() if v or k in declared}
        new.close()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    ops, reqs = _policy(conn)
    weaker, tighter = [], []
    for k in sorted(declared - set(found), key=str):            # a typo must not quietly leave a kind unjudged
        weaker.append(f"declares {k!r}, which is not a kind of fact C11 knows")
    for name, risk in ops.items():
        if name not in new_ops:
            weaker.append(f"operation {name} removed from the allow-list policy")
        elif RISK_ORDER[new_ops[name]] < RISK_ORDER[risk]:
            weaker.append(f"{name} risk lowered {risk} -> {new_ops[name]}")
        elif RISK_ORDER[new_ops[name]] > RISK_ORDER[risk]:
            tighter.append(f"{name} risk raised {risk} -> {new_ops[name]}")
    for rid, r in reqs.items():
        n = new_reqs.get(rid)
        if n is None:
            weaker.append(f"requirement {rid} removed")
            continue
        for field, wider in (("max_c", lambda a, b: b > a), ("min_c", lambda a, b: b < a),
                             ("tol_c", lambda a, b: b > a), ("max_excursion_min", lambda a, b: b > a)):
            a, b = r[field], n[field]
            if a == b:
                continue
            if a is None or b is None:
                (weaker if b is None else tighter).append(f"{rid}.{field} {a} -> {b}")   # limit removed / added
            elif wider(a, b):
                weaker.append(f"{rid}.{field} widened {a:g} -> {b:g}")
            else:
                tighter.append(f"{rid}.{field} tightened {a:g} -> {b:g}")
        if r["category"] != n["category"]:
            weaker.append(f"{rid} moved from {r['category']} to {n['category']}")
        for code in sorted(set(r["countries"]) - set(n["countries"])):
            weaker.append(f"{rid} no longer applies in {code}")
        for code in sorted(set(n["countries"]) - set(r["countries"])):
            tighter.append(f"{rid} now also applies in {code}")
    old = _authority(conn)
    _compare_authority(old, stated, weaker, tighter)
    verdict = "HOLD" if weaker else "ALLOW"
    return {"verdict": verdict, "weakens": weaker, "tightens": tighter,
            "compared": ["operations", "requirements"] + [k for k in old if k in stated],
            "unchanged": [k for k in old if k not in stated],
            "headline": (f"weakens {len(weaker)} protection(s); our rule is two approvers with independent authority "
                         f"paths, but no sign-off step for policy files is built"
                         if weaker else f"no protection weakened ({len(tighter)} tightened)")}
