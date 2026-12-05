"""Updating ColdGuard itself (SCOPE §16). The guard is a target too: a release that quietly drops a check is
the cheapest way around it. So the guard's own updates pass the same kind of gate as the vendors' (C7):

  signer     the release is signed by someone whose role is security_lead in the graph (a vendor can't ship it)
  integrity  the image hash is recorded with the Version and checked at install
  check diff the release's `checks` list is compared with what each targeted store runs now. A dropped check is
             a weakening (C11's rule): HOLD for two approvers with independent authority paths, and the answer
             lists what would be exposed, e.g. dropping C2 exposes the batches on units that share a rack
  freeze     never while an incident is open at a targeted store
  staged     canary (one store) -> 5pct -> all, in order
  lifeboat   install keeps the running version as the fallback; after install a known-answer self-test runs
             (a harmful change must be blocked, within the release's decide timeout). If it fails, the store
             rolls back to the fallback automatically.

Fallback images and a self-test before trusting new code follow E. White, Making Embedded Systems (2nd ed.),
on updating code in the field.
"""

from __future__ import annotations

import hashlib
import json
import time
from datetime import datetime

from coldguard import decide as core
from coldguard.fleet import GUARD_SIGNER_ROLE
from coldguard.sim.emulator import make_controller

STAGES = ["canary", "5pct", "all"]
ABLATE_FOR = {"C1": "contents", "C2": "racks", "C4": "window", "C5": "authority", "C6": "fleet"}
ALL_CHECKS = ["R2", "C1", "C2", "C3", "C4", "C5", "C6", "C9", "C10", "AI"]


def image_sha256(release: dict) -> str:
    """The hash of the release image. Here the image is its manifest (checks and config)."""
    body = {"version": release["version"], "checks": sorted(release["checks"]), "config": release.get("config", {})}
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()


def _rows(conn, q, **p):
    return [dict(r) for r in conn.execute(q, p).fetchall()]


def _stores(conn, release) -> list[str]:
    if release["stage"] == "all":
        return [r["id"] for r in _rows(conn, "MATCH (s:Store) RETURN s.id AS id ORDER BY id")]
    return list(release.get("stores", []))


def _exposed(conn, check: str, stores: list[str]) -> dict:
    """What a dropped check would leave unguarded at these stores."""
    if check == "C2":                       # batches on units that share a rack with another unit
        rows = _rows(conn, """
            MATCH (st:Store)-[:HAS_RACK]->(r:Rack)-[:COOLS]->(u:Unit)-[:HOLDS]->(b:Batch)
            WHERE st.id IN $s AND EXISTS { (r)-[:COOLS]->(o:Unit) WHERE o <> u }
            RETURN st.id AS site, u.id AS unit, b.id AS batch, coalesce(b.value_eur, 0) AS value ORDER BY batch""", s=stores)
    else:                                   # every batch the check guards at the targeted stores
        rows = _rows(conn, """
            MATCH (st:Store)-[:HAS_RACK]->(:Rack)-[:COOLS]->(u:Unit)-[:HOLDS]->(b:Batch)
            WHERE st.id IN $s
            RETURN st.id AS site, u.id AS unit, b.id AS batch, coalesce(b.value_eur, 0) AS value ORDER BY batch""", s=stores)
    return {"units": sorted({r["unit"] for r in rows}), "batches": [r["batch"] for r in rows],
            "value_eur": sum(r["value"] for r in rows)}


def assess(conn, release: dict) -> dict:
    """release = {version, sha256, checks, config, signed_by, stage, stores}. Returns verdict and reasons."""
    stores = _stores(conn, release)
    block, hold, exposed = [], [], {}
    signer = _rows(conn, "MATCH (p:Person {id: $p})-[:HAS_ROLE]->(r:Role) RETURN r.name AS role", p=release["signed_by"])
    if not any(r["role"] == GUARD_SIGNER_ROLE for r in signer):
        block.append(f"signer {release['signed_by']} is not a {GUARD_SIGNER_ROLE} in the graph")
    if release.get("sha256") != image_sha256(release):
        block.append("image hash does not match the release manifest")
    unknown = sorted(set(release["checks"]) - set(ALL_CHECKS))
    if unknown:
        block.append(f"unknown checks {unknown}")
    if release["stage"] not in STAGES:
        block.append(f"unknown stage {release['stage']}")
    else:
        done = {r["stage"] for r in _rows(conn, """
            MATCH (:Version {id: $id})-[r:ROLLED_OUT_TO]->(:Store) RETURN DISTINCT r.stage AS stage""",
            id="ColdGuard@" + release["version"])}
        missing = [s for s in STAGES[:STAGES.index(release["stage"])] if s not in done]
        if missing:
            block.append(f"staged rollout: {', '.join(missing)} must come before {release['stage']}")
        if release["stage"] == "canary" and len(stores) != 1:
            block.append("the canary stage is exactly one store")

    running = _rows(conn, """
        MATCH (gi:GuardInstance)-[:PROTECTS]->(st:Store) WHERE st.id IN $s
        MATCH (gi)-[:RUNS]->(v:Version) RETURN st.id AS site, v.version AS version, v.checks AS checks""", s=stores)
    dropped = sorted({c for r in running for c in (r["checks"] or []) if c not in release["checks"]})
    for c in dropped:
        exposed[c] = _exposed(conn, c, stores)
        hold.append(f"drops check {c}: exposes {len(exposed[c]['batches'])} batch(es) on "
                    f"{len(exposed[c]['units'])} unit(s), EUR {exposed[c]['value_eur']:,}")
    incidents = _rows(conn, """
        MATCH (i:Incident {status: 'open'})<-[:PART_OF]-(:Change)-[:ON]->(x)
        OPTIONAL MATCH (x)<-[:COOLS]-(:Rack)<-[:HAS_RACK]-(su:Store)
        WITH i, coalesce(su.id, x.id) AS site WHERE site IN $s
        RETURN DISTINCT i.id AS id, site""", s=stores)
    if incidents:
        hold.append("open incident at a targeted store (" + ", ".join(f"{r['id']} at {r['site']}" for r in incidents)
                    + "): guard updates wait until it is closed")

    verdict = "BLOCK" if block else "HOLD" if hold else "ALLOW"
    return {"release": release["version"], "verdict": verdict, "stage": release["stage"], "stores": stores,
            "reasons": block + hold, "dropped": dropped, "exposed": exposed,
            "needs_approvers": 2 if dropped else (1 if hold else 0),
            "headline": "; ".join(block + hold) or f"no check dropped; {release['stage']} install allowed"}


def approve(conn, release: dict, approvals: list[str], at: datetime) -> list[list[str]]:
    """Two approvers with independent authority paths to the targeted stores. Returns their paths."""
    stores = _stores(conn, release)
    paths = []
    for who in approvals:
        if who == release["signed_by"]:
            raise core.NotApproved(f"{who} signed the release and can't approve it")
        found = None
        for s in stores:
            r = _rows(conn, core.Q_ANY_AUTHORITY, site=s, person=who, today=at.date().isoformat())
            if r:
                found = r[0]["path"]
                break
        if not found:
            raise core.NotApproved(f"{who} has no authority path to {', '.join(stores)}")
        for other in paths:
            shared = set(other[:-1]) & set(found[:-1])
            if shared:
                raise core.NotApproved(f"not independent: {who} shares {', '.join(sorted(shared))}")
        paths.append(found)
    return paths


def self_test(conn, release: dict, store: str, at: datetime) -> tuple[bool, str]:
    """Known-answer test with the release's checks and config: a harmful setpoint must be blocked, in time."""
    unit = _rows(conn, """
        MATCH (:Store {id: $s})-[:HAS_RACK]->(:Rack)-[:COOLS]->(u:Unit)-[:HOLDS]->(:Batch)-[:OF]->(:Product)
              -[:IN]->(:Category)-[:REQUIRES]->(q:Requirement)
        MATCH (u)<-[:CONTROLS]-(:Controller)-[:IS_MODEL]->(cm:ControllerModel)
        RETURN u.id AS unit, max(q.max_c) AS max_c, u.kind AS kind, u.setpoint_c AS setpoint_c, cm.name AS model
        ORDER BY unit LIMIT 1""", s=store)
    if not unit:
        return True, "no stocked unit to test against"
    ablate = frozenset(ABLATE_FOR[c] for c in ABLATE_FOR if c not in release["checks"]) | {"authority", "window", "fleet"}
    limit_s = float(release.get("config", {}).get("decide_timeout_s", 10.0))
    t0 = time.perf_counter()
    d = core.decide(conn, core.Proposal("selftest", "set_setpoint", store, unit[0]["unit"],
                                        {"setpoint_c": float(unit[0]["max_c"]) + 10}, at, "selftest"),
                    current=make_controller({"unit_id": unit[0]["unit"], "address": 0, "kind": unit[0]["kind"],
                                             "model": unit[0]["model"], "setpoint_c": unit[0]["setpoint_c"]}).cfg,
                    ablate=ablate)
    took = time.perf_counter() - t0
    if d.verdict != "BLOCK":
        return False, f"known-harmful change on {unit[0]['unit']} was not blocked ({d.verdict})"
    if took > limit_s:
        return False, f"decision took {took:.2f} s, over the release's {limit_s:g} s limit"
    return True, f"known-harmful change on {unit[0]['unit']} blocked in {took:.2f} s"


def install(conn, release: dict, at: datetime, approvals: list[str] = ()) -> dict:
    """Assess, then install store by store. Each store self-tests the new version and rolls back on failure."""
    a = assess(conn, release)
    if a["verdict"] == "BLOCK":
        return {**a, "installed": [], "rolled_back": []}
    if a["verdict"] == "HOLD":
        if len(approvals) < a["needs_approvers"]:
            return {**a, "installed": [], "rolled_back": [], "approvals_needed": a["needs_approvers"]}
        if any("open incident" in r for r in a["reasons"]):
            return {**a, "installed": [], "rolled_back": []}        # no approval overrides the freeze
        a["approved_by"] = approve(conn, release, list(approvals), at)
    vid = "ColdGuard@" + release["version"]
    conn.execute("""MERGE (v:Version {id: $id}) SET v.product = 'ColdGuard', v.version = $ver, v.sha256 = $sha,
                    v.checks = $checks, v.config = $config, v.signed_by = $by""",
                 {"id": vid, "ver": release["version"], "sha": release["sha256"], "checks": list(release["checks"]),
                  "config": json.dumps(release.get("config", {}), sort_keys=True), "by": release["signed_by"]})
    installed, rolled_back = [], []
    for s in a["stores"]:
        _switch(conn, s, vid)
        ok, why = self_test(conn, release, s, at)
        if ok:
            installed.append({"store": s, "self_test": why})
            conn.execute("""MATCH (v:Version {id: $id}), (st:Store {id: $s})
                            CREATE (v)-[:ROLLED_OUT_TO {stage: $stage, at: datetime($at)}]->(st)""",
                         {"id": vid, "s": s, "stage": release["stage"], "at": at.isoformat()})
        else:
            back = rollback(conn, s)
            rolled_back.append({"store": s, "self_test": why, "now_running": back})
    return {**a, "installed": installed, "rolled_back": rolled_back}


def _switch(conn, store: str, vid: str) -> None:
    """RUNS the new version; the version it replaces becomes the fallback."""
    conn.execute("""
        MATCH (gi:GuardInstance)-[:PROTECTS]->(:Store {id: $s}), (new:Version {id: $id})
        OPTIONAL MATCH (gi)-[run:RUNS]->(old:Version)
        OPTIONAL MATCH (gi)-[fb:HAS_FALLBACK]->(pf:Version)
        WITH gi, new, run, old, fb, pf WHERE old IS NULL OR old <> new
        SET gi.prior_fallback = pf.id
        DELETE run, fb
        CREATE (gi)-[:RUNS]->(new)
        FOREACH (_ IN CASE WHEN old IS NULL THEN [] ELSE [1] END | CREATE (gi)-[:HAS_FALLBACK]->(old))""",
                 {"s": store, "id": vid})


def rollback(conn, store: str) -> str | None:
    """Back to the fallback version, which keeps its own fallback; the failed version is dropped."""
    r = _rows(conn, """
        MATCH (gi:GuardInstance)-[:PROTECTS]->(:Store {id: $s}), (gi)-[run:RUNS]->(:Version),
              (gi)-[fb:HAS_FALLBACK]->(prev:Version)
        DELETE run, fb
        CREATE (gi)-[:RUNS]->(prev)
        WITH gi, prev
        OPTIONAL MATCH (pf:Version {id: gi.prior_fallback})
        FOREACH (_ IN CASE WHEN pf IS NULL THEN [] ELSE [1] END | CREATE (gi)-[:HAS_FALLBACK]->(pf))
        REMOVE gi.prior_fallback
        RETURN prev.version AS version""", s=store)
    return r[0]["version"] if r else None


def ablations(conn, store: str) -> frozenset:
    """The checks a store's installed release leaves out, as decide() ablations (none for a full release)."""
    r = running(conn, store)
    if not r or r.get("checks") is None:
        return frozenset()
    return frozenset(ABLATE_FOR[c] for c in ABLATE_FOR if c not in r["checks"])


def running(conn, store: str) -> dict:
    r = _rows(conn, """
        MATCH (gi:GuardInstance)-[:PROTECTS]->(:Store {id: $s})
        OPTIONAL MATCH (gi)-[:RUNS]->(v:Version) OPTIONAL MATCH (gi)-[:HAS_FALLBACK]->(f:Version)
        RETURN v.version AS running, f.version AS fallback, v.checks AS checks""", s=store)
    return r[0] if r else {}


def release(version: str, checks: list[str], signed_by: str, stage: str, stores: list[str],
            config: dict | None = None) -> dict:
    r = {"version": version, "checks": list(checks), "config": config or {}, "signed_by": signed_by,
         "stage": stage, "stores": stores}
    r["sha256"] = image_sha256(r)
    return r
