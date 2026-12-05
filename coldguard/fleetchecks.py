"""Fleet-level checks: C7 update gate, C8 exposure triage, C11 policy-weakening check.

C7  A signed vendor update says *who* sent it, not *what it endangers*. It must also be a release the vendor
    published, with the published image hash, not a silent downgrade, and leave every controller a fallback
    image (E. White, Making Embedded Systems, 2nd ed., on updating code). The gate follows
    Update -> SETS params -> ControllerModel -> Controllers -> Units -> Batches -> Requirements,
    runs the same contents check on every unit it would reach, and enforces a staged rollout
    (one store, then 5%, then all).
C8  Rank supervisors by what an attacker could reach through them: exposure (internet, default
    credentials, a route around the gateway) times what sits behind them (criticality and value).
C11 A new policy (operation risk levels, temperature requirements) is compared with the current one.
    Anything that removes or widens a protection is a weakening and needs two independent approvers.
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
    """Making Embedded Systems (2nd ed.) on updating code: a published version, the right image hash, no silent downgrade, and a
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
        notes.append("no image hash supplied: checked against the published release (the gateway hashes an uploaded image)")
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
        "MATCH (c:Category)-[:REQUIRES]->(q:Requirement) RETURN q.id AS id, c.name AS category, q.min_c AS min_c, "
        "q.max_c AS max_c, q.tol_c AS tol_c, q.max_excursion_min AS max_excursion_min").fetchall()}
    return ops, reqs


def policy_check(conn, proposed_policy: str) -> dict:
    tmp = Path(tempfile.mkdtemp(prefix="coldguard-policy-"))
    try:
        new = graphio.connect(tmp / "p")
        graphio.run_file(new, graphio.PKG / "schema.cypher")
        graphio.run_script(new, proposed_policy)
        new.commit()
        new_ops, new_reqs = _policy(new)
        new.close()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    ops, reqs = _policy(conn)
    weaker, tighter = [], []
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
    verdict = "HOLD" if weaker else "ALLOW"
    return {"verdict": verdict, "weakens": weaker, "tightens": tighter,
            "headline": (f"weakens {len(weaker)} protection(s): needs two approvers with independent authority paths"
                         if weaker else f"no protection weakened ({len(tighter)} tightened)")}
