"""The fleet ColdGuard judges: read from a fleet file and the rule files it lists.

The demo fleet is data/fleet/demo.json (three sites in three countries, eleven units). All names are fictional;
batches, people and network paths are synthetic. Controller defaults are our own assumptions; models are labelled
"(emulated)". A business describes its own fleet in a file of the same shape and loads it with
`python -m coldguard build-fleet --fleet FILE` (README, "Use it on your own fleet").

Each site names its country; each rule file holds one country's temperature rules with their sources. The graph
links a rule to the countries it applies in, and ColdGuard applies to each batch the rule of the country its site
is in. A product with no rule for that country is held for a person (C1).

The same data feeds two consumers that must never disagree:
  - the Relate graph (`load_into`), which ColdGuard reasons over;
  - the device emulators (`devices`), which know nothing about contents, like real controllers.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from coldguard.sim.controller import EKC202, MODELS, XR60CX

DEMO_FLEET = Path(__file__).resolve().parent.parent / "data" / "fleet" / "demo.json"


def read(path: Path) -> tuple[dict, list[dict], list[dict]]:
    """The fleet file, the jurisdictions and the rules it lists (each rule with the countries it applies in)."""
    path = Path(path)
    data = json.loads(path.read_text(encoding="utf-8"))
    jurisdictions, rules = [], []
    for ref in data.get("rules", []):
        rf = json.loads((path.parent / ref).read_text(encoding="utf-8"))
        j = rf.get("jurisdiction")
        if j:
            jurisdictions.append(j)
        for r in rf["rules"]:
            rules.append({**r, "applies_in": r.get("applies_in") or [j["code"]], "file": ref})
    return data, jurisdictions, rules


def load(path: Path) -> None:
    """Make `path` the fleet this module describes (the module-level names below are rebound)."""
    global FLEET_FILE, DATA, JURISDICTIONS, RULES, SITES, SUPERVISORS, RACKS, UNITS, PRODUCTS, BATCHES, PEOPLE
    global MAY_CHANGE, PERSON_SITE, DELEGATIONS, AGENTS, VENDORS, RELEASES, DUAL_BANK, SENSORS, NET_NODES, ROUTES
    global WINDOWS, GATEWAY_PASSWORDS
    FLEET_FILE = Path(path)
    DATA, JURISDICTIONS, RULES = read(FLEET_FILE)
    d = DATA
    SITES = d["sites"]
    SUPERVISORS = d["supervisors"]                 # one web supervisor per site, the real attack surface
    RACKS = d["racks"]
    # unit, rack, Modbus address, thermal preset, controller model, setpoint
    UNITS = [(u["id"], u["rack"], u["modbus_address"], u["thermal_preset"], MODELS[u["controller_model"]],
              float(u["setpoint_c"])) for u in d["units"]]
    PRODUCTS = [(p["name"], p["category"]) for p in d["products"]]
    # batch, unit, product, quantity, unit, value in euros
    BATCHES = [(b["id"], b["unit"], b["product"], b["qty"], b["qty_unit"], b["value_eur"]) for b in d["batches"]]
    PEOPLE = [(p["id"], p["name"], p["role"], p.get("works_for")) for p in d["people"]]
    # role -> site it may change, and which operations
    MAY_CHANGE = [(m["role"], m["site"], m["ops"]) for m in d["may_change"]]
    # Store managers may change only their own site; the role nodes are shared, so the scope is per person.
    PERSON_SITE = dict(d.get("person_site", {}))
    DELEGATIONS = [(x["delegate"], x["principal"], x["until"]) for x in d.get("delegations", [])]
    # AI agents act only through a human who delegated them: a narrower set of operations, and an expiry.
    AGENTS = [(a["id"], a["name"], a["acts_for"], a["until"], a["ops"]) for a in d.get("agents", [])]
    VENDORS = d["vendors"]
    # Firmware releases each vendor has published, per controller model, for the version and hash checks before
    # an update and the fallback (lifeboat) image. Synthetic: the image hashes are SHA-256 of a label.
    RELEASES = [(r["model"], r["version"]) for r in d.get("firmware_releases", [])]
    # Dual-bank controllers keep the previous image when they install a new one, so they always have a fallback.
    # Synthetic assumption, stated in the README: the emulated EKC 202s are dual-bank, the XR60CXs are not.
    DUAL_BANK = dict(d.get("dual_bank", {}))
    SENSORS = [(s["id"], s["unit"]) for s in d.get("sensors", [])]    # independent sensors (ring 3)
    NET_NODES = [(n["id"], n["kind"]) for n in d.get("net_nodes", [])]
    ROUTES = [(r["src"], r["dst"], r["via"]) for r in d.get("routes", [])]
    WINDOWS = d.get("windows", [])                 # maintenance windows when parameter changes are expected
    # Gateway accounts: the gateway authenticates people (graph Person ids), not devices. Synthetic demo
    # credentials for the emulated fleet only.
    GATEWAY_PASSWORDS = {i: f"demo-{i.lower()}" for i in [p[0] for p in PEOPLE] + [a[0] for a in AGENTS]}


load(os.environ.get("COLDGUARD_FLEET") or DEMO_FLEET)

# ColdGuard's own releases ("who guards the guard?", SCOPE §16): each release lists the checks it contains, so a
# release that drops one is visible as a graph diff. One guard instance per store.
GUARD_CHECKS = ["R2", "C1", "C2", "C3", "C4", "C5", "C6", "C9", "C10", "AI"]
GUARD_RELEASES = [("0.9", GUARD_CHECKS), ("1.0", GUARD_CHECKS)]
GUARD_SIGNER_ROLE = "security_lead"


def image_sha256(product: str, version: str) -> str:
    import hashlib
    return hashlib.sha256(f"{product}|{version}|synthetic-image".encode()).hexdigest()


_CYPHER = """
UNWIND $vendors AS v MERGE (:Vendor {name: v});

UNWIND $models AS m
MERGE (cm:ControllerModel {name: m.name})
SET cm.vendor = m.vendor, cm.setpoint_min = m.setpoint_min, cm.setpoint_max = m.setpoint_max,
    cm.defrost_term_max = m.defrost_term_max, cm.defrost_max_max = m.defrost_max_max, cm.kind = m.kind
WITH cm, m MATCH (v:Vendor {name: m.vendor}) MERGE (cm)-[:MADE_BY]->(v);

UNWIND $sites AS s CREATE (:Store {id: s.id, name: s.name, kind: s.kind, country: s.country});

UNWIND $jurisdictions AS j CREATE (:Jurisdiction {code: j.code, name: j.name});
UNWIND $sites AS s MATCH (st:Store {id: s.id}), (j:Jurisdiction {code: s.country}) CREATE (st)-[:IN_COUNTRY]->(j);

UNWIND $rules AS r MERGE (c:Category {name: r.category})
CREATE (c)-[:REQUIRES]->(q:Requirement {id: r.id, min_c: r.min_c, max_c: r.max_c, tol_c: r.tol_c,
                                         max_excursion_min: r.max_excursion_min, source: r.source, basis: r.basis})
WITH q, r UNWIND r.applies_in AS code MATCH (j:Jurisdiction {code: code}) CREATE (q)-[:APPLIES_IN]->(j);

UNWIND $racks AS r MATCH (s:Store {id: r.site})
CREATE (s)-[:HAS_RACK]->(:Rack {id: r.id, name: r.name});

UNWIND $units AS u MATCH (r:Rack {id: u.rack})
CREATE (r)-[:COOLS]->(:Unit {id: u.id, kind: u.kind, setpoint_c: u.setpoint, modbus_address: u.address});

UNWIND $controllers AS c
MATCH (u:Unit {id: c.unit}), (m:ControllerModel {name: c.model})
CREATE (ctl:Controller {id: c.id, firmware: c.firmware, internet_exposed: false, default_creds: false})
CREATE (ctl)-[:CONTROLS]->(u), (ctl)-[:IS_MODEL]->(m);

UNWIND $supervisors AS s
MATCH (st:Store {id: s.site}), (m:ControllerModel {name: s.model})
CREATE (sup:Controller:Supervisor {id: s.id, firmware: s.firmware, internet_exposed: s.internet_exposed,
                                   default_creds: s.default_creds})
CREATE (sup)-[:IS_MODEL]->(m), (sup)-[:SUPERVISES]->(st)
WITH sup, st MATCH (st)-[:HAS_RACK]->()-[:COOLS]->(:Unit)<-[:CONTROLS]-(ctl:Controller)
CREATE (sup)-[:MANAGES]->(ctl);

UNWIND $products AS p MERGE (c:Category {name: p.category})
MERGE (pr:Product {name: p.name}) MERGE (pr)-[:IN]->(c);

UNWIND $batches AS b MATCH (u:Unit {id: b.unit}), (p:Product {name: b.product})
CREATE (u)-[:HOLDS]->(:Batch {id: b.id, qty: b.qty, qty_unit: b.qty_unit, value_eur: b.value_eur})-[:OF]->(p);

UNWIND $roles AS r MERGE (:Role {name: r});

UNWIND $people AS p MATCH (r:Role {name: p.role})
CREATE (pe:Person {id: p.id, name: p.name})-[:HAS_ROLE]->(r)
WITH pe, p WHERE p.vendor IS NOT NULL MATCH (v:Vendor {name: p.vendor}) CREATE (pe)-[:WORKS_FOR]->(v);

UNWIND $may_change AS m MATCH (r:Role {name: m.role}), (s:Store {id: m.site})
CREATE (r)-[:MAY_CHANGE {ops: m.ops}]->(s);

UNWIND $person_site AS ps MATCH (p:Person {id: ps.person}), (s:Store {id: ps.site})
CREATE (p)-[:ASSIGNED_TO]->(s);

UNWIND $agents AS a MATCH (p:Person {id: a.for})
CREATE (:Agent {id: a.id, name: a.name})-[:ACTS_FOR {until: date(a.until), ops: a.ops}]->(p);

UNWIND $delegations AS d MATCH (a:Person {id: d.delegate}), (b:Person {id: d.principal})
CREATE (a)-[:DELEGATED_BY {until: date(d.until)}]->(b);

UNWIND $sensors AS s MATCH (u:Unit {id: s.unit})
CREATE (u)-[:MONITORED_BY]->(:Sensor {id: s.id, independent: true});

UNWIND $net_nodes AS n CREATE (:NetNode {id: n.id, kind: n.kind});
MATCH (sup:Supervisor) CREATE (sup)-[:IS_NET]->(:NetNode {id: sup.id, kind: 'supervisor'});

UNWIND $routes AS r MATCH (a:NetNode {id: r.src}), (b:NetNode {id: r.dst})
CREATE (a)-[:ROUTES_TO {via: r.via}]->(b);

UNWIND $windows AS w MATCH (s:Store {id: w.site})
CREATE (s)-[:HAS_WINDOW]->(:Window {id: w.id, days: w.days, start: w.start, end: w.end});

UNWIND $releases AS r MATCH (cm:ControllerModel {name: r.model})-[:MADE_BY]->(v:Vendor)
CREATE (v)-[:PUBLISHED]->(:Version {id: r.id, product: r.model, version: r.version, sha256: r.sha256})-[:FOR_MODEL]->(cm);

UNWIND $controllers AS c MATCH (ctl:Controller {id: c.id}), (r:Version {id: c.model + '@' + c.firmware})
SET ctl.dual_bank = c.dual_bank
CREATE (ctl)-[:RUNS]->(r)
FOREACH (_ IN CASE WHEN c.dual_bank THEN [1] ELSE [] END | CREATE (ctl)-[:HAS_FALLBACK]->(r));

UNWIND $guard_releases AS g
CREATE (:Version {id: 'ColdGuard@' + g.version, product: 'ColdGuard', version: g.version, sha256: g.sha256,
                  checks: g.checks});

UNWIND $sites AS s MATCH (st:Store {id: s.id}), (cur:Version {id: 'ColdGuard@1.0'}), (fb:Version {id: 'ColdGuard@0.9'})
CREATE (gi:GuardInstance {id: 'GI-' + s.id})-[:PROTECTS]->(st), (gi)-[:RUNS]->(cur), (gi)-[:HAS_FALLBACK]->(fb);

UNWIND $models AS m MATCH (cm:ControllerModel {name: m.name}), (o:Operation)
WHERE o.name IN m.ops CREATE (o)-[:ALLOWED_FOR]->(cm);
"""

_CASE_OPS = ["read_status", "set_setpoint", "start_defrost", "set_defrost_schedule", "set_defrost_termination",
             "set_alarm_limits"]
_SUP_OPS = ["read_status", "set_setpoint", "start_defrost", "set_defrost_schedule", "set_defrost_termination",
            "set_alarm_limits", "set_alarm_notify", "manage_users", "restore_config", "firmware_update",
            "clear_history", "debug_modbus_tool"]


def params() -> dict:
    """Query parameters for `_CYPHER`."""
    models = [
        {"name": m.name, "vendor": m.vendor, "setpoint_min": m.setpoint_min, "setpoint_max": m.setpoint_max,
         "defrost_term_max": m.defrost_term_max, "defrost_max_max": m.defrost_max_max, "kind": "case",
         "ops": _CASE_OPS}
        for m in (EKC202, XR60CX)
    ] + [
        {"name": n, "vendor": v, "setpoint_min": None, "setpoint_max": None, "defrost_term_max": None,
         "defrost_max_max": None, "kind": "supervisor", "ops": _SUP_OPS}
        for n, v in {(s["model"], s["vendor"]) for s in SUPERVISORS}
    ]
    return {
        "vendors": VENDORS,
        "models": sorted(models, key=lambda m: m["name"]),
        "sites": SITES,
        "jurisdictions": JURISDICTIONS,
        "rules": [{k: r[k] for k in ("id", "category", "min_c", "max_c", "tol_c", "max_excursion_min", "source",
                                     "basis", "applies_in")} for r in RULES],
        "racks": RACKS,
        "units": [{"id": u, "rack": r, "address": a, "kind": k, "setpoint": sp} for u, r, a, k, _, sp in UNITS],
        "controllers": [{"id": f"CTL-{u}", "unit": u, "model": m.name, "firmware": "1.0",
                         "dual_bank": DUAL_BANK[m.name]} for u, _, _, _, m, _ in UNITS],
        "releases": [{"id": f"{m}@{v}", "model": m, "version": v, "sha256": image_sha256(m, v)} for m, v in RELEASES],
        "guard_releases": [{"version": v, "checks": c, "sha256": image_sha256("ColdGuard", v)}
                           for v, c in GUARD_RELEASES],
        "supervisors": SUPERVISORS,
        "products": [{"name": n, "category": c} for n, c in PRODUCTS],
        "batches": [{"id": b, "unit": u, "product": p, "qty": q, "qty_unit": qu, "value_eur": v}
                    for b, u, p, q, qu, v in BATCHES],
        "roles": sorted({r for _, _, r, _ in PEOPLE}),
        "people": [{"id": i, "name": n, "role": r, "vendor": v} for i, n, r, v in PEOPLE],
        "may_change": [{"role": r, "site": s, "ops": ops} for r, s, ops in MAY_CHANGE],
        "person_site": [{"person": p, "site": s} for p, s in PERSON_SITE.items()],
        "delegations": [{"delegate": a, "principal": b, "until": d} for a, b, d in DELEGATIONS],
        "agents": [{"id": i, "name": n, "for": f, "until": u, "ops": ops} for i, n, f, u, ops in AGENTS],
        "sensors": [{"id": i, "unit": u} for i, u in SENSORS],
        "net_nodes": [{"id": i, "kind": k} for i, k in NET_NODES],
        "routes": [{"src": a, "dst": b, "via": v} for a, b, v in ROUTES],
        "windows": WINDOWS,
    }


def load_into(conn) -> None:
    """Load the demo fleet into a store that already has the schema and policy seed applied."""
    from coldguard.graphio import statements

    p = params()
    for st in statements(_CYPHER):
        names = {k for k in p if f"${k}" in st}
        conn.execute(st, {k: p[k] for k in names})
    conn.commit()


def devices() -> dict:
    """What the emulators know: per site, its supervisor and case controllers. No contents, no people."""
    out = {}
    for site in SITES:
        sup = next(s for s in SUPERVISORS if s["site"] == site["id"])
        racks = {r["id"] for r in RACKS if r["site"] == site["id"]}
        out[site["id"]] = {
            "supervisor": {"id": sup["id"], "model": sup["model"],
                           "users": {"admin": "admin"} if sup["default_creds"] else {"admin": "S3cure-" + site["id"]}},
            "units": [{"unit_id": u, "address": a, "kind": k, "model": m.name, "setpoint_c": sp,
                       "sensor": next((i for i, su in SENSORS if su == u), None)}
                      for u, r, a, k, m, sp in UNITS if r in racks],
        }
    return out
