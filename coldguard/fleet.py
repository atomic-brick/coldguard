"""The demo fleet: three sites, eleven units, and everything the graph needs to judge a change.

All names are fictional. Controller behaviour is modelled on public manuals; models are labelled
"(emulated)". Batches, people and network paths are synthetic and stated as such in the README.

The same Python data feeds two consumers that must never disagree:
  - the Relate graph (`load_into`), which ColdGuard reasons over;
  - the device emulators (`devices`), which know nothing about contents, like real controllers.
"""

from __future__ import annotations

from coldguard.sim.controller import EKC202, XR60CX

SITES = [
    {"id": "S1", "name": "Supermarket A (Normandy)", "kind": "supermarket", "country": "FR"},
    {"id": "S2", "name": "Supermarket B (Brittany)", "kind": "supermarket", "country": "FR"},
    {"id": "H1", "name": "Hospital blood bank (Rennes)", "kind": "hospital", "country": "FR"},
]

SUPERVISORS = [  # one web supervisor per site, the real attack surface
    {"id": "SUP-S1", "site": "S1", "model": "XWEB-style supervisor (emulated)", "vendor": "Dixell",
     "firmware": "5.2", "internet_exposed": True, "default_creds": True},
    {"id": "SUP-S2", "site": "S2", "model": "AK-SM 800A-style supervisor (emulated)", "vendor": "Danfoss",
     "firmware": "5.4.0", "internet_exposed": True, "default_creds": False},
    {"id": "SUP-H1", "site": "H1", "model": "AK-SM 800A-style supervisor (emulated)", "vendor": "Danfoss",
     "firmware": "5.4.0", "internet_exposed": False, "default_creds": False},
]

RACKS = [
    {"id": "R1", "site": "S1", "name": "Chilled pack"},
    {"id": "R2", "site": "S1", "name": "Frozen pack"},
    {"id": "R3", "site": "S2", "name": "Chilled pack"},
    {"id": "R4", "site": "S2", "name": "Frozen pack"},
    {"id": "R5", "site": "H1", "name": "Shared condensing unit"},
    {"id": "R6", "site": "H1", "name": "Plasma freezer pack"},
]

# unit, rack, Modbus address, thermal preset, controller model, setpoint
UNITS = [
    ("U01", "R1", 1, "chiller", XR60CX, 3.0),
    ("U02", "R1", 2, "chiller", XR60CX, 3.0),
    ("U03", "R1", 3, "chiller", XR60CX, 4.0),
    ("U04", "R2", 4, "freezer", XR60CX, -22.0),
    ("U05", "R3", 1, "chiller", EKC202, 3.0),
    ("U06", "R4", 2, "freezer", EKC202, -22.0),
    ("U07", "R5", 1, "blood_fridge", EKC202, 4.0),
    ("U08", "R5", 2, "blood_fridge", EKC202, 5.0),
    ("U09", "R6", 3, "plasma_freezer", EKC202, -30.0),
    ("U10", "R3", 3, "chiller", EKC202, 3.0),
    ("U11", "R1", 5, "chiller", XR60CX, 3.0),
]

PRODUCTS = [  # product, category
    ("Whole milk 1 L", "chilled_food"), ("Ready meals", "chilled_food"), ("Fresh salmon", "chilled_food"),
    ("Frozen peas", "frozen_food"), ("Ice cream", "frozen_food"),
    ("Red cell concentrate", "blood_red_cells"), ("Influenza vaccine", "vaccine"),
    ("Fresh frozen plasma", "blood_plasma"), ("Canned drinks", "beverages"),
]

# batch, unit, product, quantity, unit, value in euros
BATCHES = [
    ("B01", "U01", "Whole milk 1 L", 400, "bottles", 480),
    ("B02", "U02", "Ready meals", 250, "packs", 1250),
    ("B03", "U03", "Fresh salmon", 60, "kg", 1500),
    ("B04", "U04", "Frozen peas", 300, "bags", 600),
    ("B05", "U04", "Ice cream", 180, "tubs", 900),
    ("B06", "U05", "Whole milk 1 L", 350, "bottles", 420),
    ("B07", "U06", "Ice cream", 220, "tubs", 1100),
    ("B17", "U07", "Red cell concentrate", 42, "bags", 8400),
    ("B18", "U08", "Influenza vaccine", 600, "doses", 7200),
    ("B19", "U09", "Fresh frozen plasma", 80, "units", 4800),
    ("B20", "U10", "Canned drinks", 900, "cans", 540),
    ("B21", "U11", "Ready meals", 120, "packs", 600),
]

PEOPLE = [  # person, name, role, works_for (vendor or None)
    ("P1", "Store manager, Supermarket A", "store_manager", None),
    ("P2", "Store manager, Supermarket B", "store_manager", None),
    ("P3", "Blood bank lab manager", "lab_manager", None),
    ("P4", "Refrigeration contractor technician", "contractor", "CoolTech Services"),
    ("P5", "Cold-chain security lead", "security_lead", None),
    ("P6", "Night-shift supervisor, Supermarket A", "shift_supervisor", None),
    ("P7", "Vendor release engineer", "vendor_engineer", "Danfoss"),
    ("P8", "Vendor release engineer (Dixell)", "vendor_engineer", "Dixell"),
]

# role -> scope nodes it may change, and which operations
MAY_CHANGE = [
    ("store_manager", "S1", ["set_setpoint", "start_defrost", "set_defrost_schedule"]),
    ("store_manager", "S2", ["set_setpoint", "start_defrost", "set_defrost_schedule"]),
    ("lab_manager", "H1", ["set_setpoint", "start_defrost"]),
    ("contractor", "S1", ["set_setpoint", "start_defrost", "set_defrost_schedule", "set_defrost_termination",
                          "set_alarm_limits", "firmware_update"]),
    ("contractor", "S2", ["set_setpoint", "start_defrost", "set_defrost_schedule", "set_defrost_termination",
                          "set_alarm_limits", "firmware_update"]),
    ("contractor", "H1", ["set_setpoint", "start_defrost", "set_defrost_termination", "set_alarm_limits"]),
    ("security_lead", "S1", ["set_alarm_notify", "manage_users"]),
    ("security_lead", "S2", ["set_alarm_notify", "manage_users"]),
    ("security_lead", "H1", ["set_alarm_notify", "manage_users"]),
]
# Store managers may change only their own site; the role nodes are shared, so the scope is per person.
PERSON_SITE = {"P1": "S1", "P2": "S2", "P3": "H1", "P6": "S1"}
DELEGATIONS = [("P6", "P1", "2026-12-31")]  # P6 acts for P1 until the date

# AI agents act only through a human who delegated them: a narrower set of operations, and an expiry.
AGENTS = [  # agent, name, acts for, until, operations
    ("A1", "Lab operations agent (AI)", "P3", "2026-12-31", ["set_setpoint", "start_defrost"]),
]

VENDORS = ["Danfoss", "Dixell", "CoolTech Services"]

# Firmware releases each vendor has published, per controller model (E. White, Making Embedded Systems, 2nd ed., ch. 10, Updating Code: version and
# hash checks before applying an update, and a lifeboat image to fall back to). Synthetic: the image hashes are
# SHA-256 of a label, standing in for the hash of a real image.
RELEASES = [(EKC202.name, v) for v in ("1.0", "2.1", "2.2", "2.3", "3.0", "9.9")] +            [(XR60CX.name, v) for v in ("1.0", "1.1")]
# Dual-bank controllers keep the previous image when they install a new one, so they always have a fallback.
# Synthetic assumption, stated in the README: the emulated EKC 202s are dual-bank, the XR60CXs are not.
DUAL_BANK = {EKC202.name: True, XR60CX.name: False}

# ColdGuard's own releases ("who guards the guard?", SCOPE §16): each release lists the checks it contains, so a
# release that drops one is visible as a graph diff. One guard instance per store.
GUARD_CHECKS = ["R2", "C1", "C2", "C3", "C4", "C5", "C6", "C9", "C10", "AI"]
GUARD_RELEASES = [("0.9", GUARD_CHECKS), ("1.0", GUARD_CHECKS)]
GUARD_SIGNER_ROLE = "security_lead"


def image_sha256(product: str, version: str) -> str:
    import hashlib
    return hashlib.sha256(f"{product}|{version}|synthetic-image".encode()).hexdigest()

# Gateway accounts. The gateway authenticates people (graph Person ids), not devices. Synthetic demo
# credentials for the emulated fleet only.
GATEWAY_PASSWORDS = {i: f"demo-{i.lower()}" for i in [p[0] for p in PEOPLE] + [a[0] for a in AGENTS]}

SENSORS = [  # independent sensors (ring 3): units without one are flagged
    ("T-U01", "U01"), ("T-U02", "U02"), ("T-U03", "U03"), ("T-U04", "U04"), ("T-U11", "U11"),
    ("T-U07", "U07"), ("T-U08", "U08"), ("T-U09", "U09"),
]

NET_NODES = [
    ("Internet", "internet"), ("GW-S1", "gateway"), ("GW-S2", "gateway"), ("GW-H1", "gateway"),
    ("LAN-S1", "lan"), ("LAN-S2", "lan"), ("LAN-H1", "lan"), ("Modem4G-S2", "cellular_modem"),
    ("VendorCloud-CoolTech", "remote_monitoring"),
]
ROUTES = [  # (from, to, via) — S2 has a contractor 4G modem that bypasses its gateway (C9 finds it)
    ("Internet", "GW-S1", "vpn"), ("GW-S1", "LAN-S1", "lan"), ("LAN-S1", "SUP-S1", "lan"),
    ("Internet", "GW-S2", "vpn"), ("GW-S2", "LAN-S2", "lan"), ("LAN-S2", "SUP-S2", "lan"),
    ("Internet", "Modem4G-S2", "cellular"), ("Modem4G-S2", "LAN-S2", "lan"),
    ("Internet", "VendorCloud-CoolTech", "https"), ("VendorCloud-CoolTech", "GW-H1", "vpn"),
    ("GW-H1", "LAN-H1", "lan"), ("LAN-H1", "SUP-H1", "lan"),
]

WINDOWS = [  # maintenance windows when parameter changes are expected
    {"id": "W-S1", "site": "S1", "days": ["Tue"], "start": "06:00", "end": "08:00"},
    {"id": "W-S2", "site": "S2", "days": ["Wed"], "start": "06:00", "end": "08:00"},
    {"id": "W-H1", "site": "H1", "days": ["Mon", "Thu"], "start": "07:00", "end": "09:00"},
]

_CYPHER = """
UNWIND $vendors AS v MERGE (:Vendor {name: v});

UNWIND $models AS m
MERGE (cm:ControllerModel {name: m.name})
SET cm.vendor = m.vendor, cm.setpoint_min = m.setpoint_min, cm.setpoint_max = m.setpoint_max,
    cm.defrost_term_max = m.defrost_term_max, cm.defrost_max_max = m.defrost_max_max, cm.kind = m.kind
WITH cm, m MATCH (v:Vendor {name: m.vendor}) MERGE (cm)-[:MADE_BY]->(v);

UNWIND $sites AS s CREATE (:Store {id: s.id, name: s.name, kind: s.kind, country: s.country});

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

UNWIND $products AS p MATCH (c:Category {name: p.category})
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
