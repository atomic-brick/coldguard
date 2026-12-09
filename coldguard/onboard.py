"""Load your own fleet: check a fleet file, build its graph, and report what ColdGuard can't protect yet.

    python -m coldguard build-fleet --fleet my_fleet.json --out my_store

Two passes. Before building, the file itself: every reference must resolve (a unit's rack, a batch's unit and
product, a controller model ColdGuard knows, a person's role and site), and every site's country must have a rule
file. After building, the graph: stock with no temperature rule in its site's country (C1 holds every change to
that unit for a person), units without an independent sensor (only configuration drift can be watched), and
supervisors reachable without passing a gateway (C9). Errors stop the build; gaps are reported and kept.
"""

from __future__ import annotations

from coldguard.sim.controller import MODELS


def validate(data: dict, jurisdictions: list[dict], rules: list[dict]) -> list[str]:
    """Problems in the fleet file that would make the graph wrong. Empty when the file is consistent."""
    errors = []

    def ids(key, field="id"):
        return [x[field] for x in data.get(key, [])]

    for key in ("sites", "racks", "units", "batches", "people"):
        seen = ids(key)
        for dup in sorted({i for i in seen if seen.count(i) > 1}):
            errors.append(f"{key}: id {dup} is used more than once")
    sites, racks, units = set(ids("sites")), set(ids("racks")), set(ids("units"))
    products, people = set(ids("products", "name")), set(ids("people"))
    roles = {p["role"] for p in data.get("people", [])}
    codes = {j["code"] for j in jurisdictions}
    for s in data.get("sites", []):
        if s.get("country") not in codes:
            errors.append(f"site {s['id']}: no rule file for its country {s.get('country')!r} (list one under \"rules\")")
    for r in data.get("racks", []):
        if r["site"] not in sites:
            errors.append(f"rack {r['id']}: unknown site {r['site']}")
    for u in data.get("units", []):
        if u["rack"] not in racks:
            errors.append(f"unit {u['id']}: unknown rack {u['rack']}")
        if u["controller_model"] not in MODELS:
            errors.append(f"unit {u['id']}: controller model {u['controller_model']!r} is not one ColdGuard knows "
                          f"({', '.join(sorted(MODELS))}); adding one means adding its ranges in sim/controller.py")
    for b in data.get("batches", []):
        if b["unit"] not in units:
            errors.append(f"batch {b['id']}: unknown unit {b['unit']}")
        if b["product"] not in products:
            errors.append(f"batch {b['id']}: unknown product {b['product']!r} (add it under \"products\")")
    for m in data.get("may_change", []):
        if m["site"] not in sites:
            errors.append(f"may_change: unknown site {m['site']} for role {m['role']}")
        if m["role"] not in roles:
            errors.append(f"may_change: role {m['role']} has no people")
    for person, site in data.get("person_site", {}).items():
        if person not in people or site not in sites:
            errors.append(f"person_site: {person} -> {site} names an unknown person or site")
    for s in data.get("supervisors", []):
        if s["site"] not in sites:
            errors.append(f"supervisor {s['id']}: unknown site {s['site']}")
    for s in data.get("sensors", []):
        if s["unit"] not in units:
            errors.append(f"sensor {s['id']}: unknown unit {s['unit']}")
    rule_ids = [r["id"] for r in rules]
    for dup in sorted({i for i in rule_ids if rule_ids.count(i) > 1}):
        errors.append(f"rules: id {dup} is used in more than one rule")
    for r in rules:
        for code in r["applies_in"]:
            if code not in codes:
                errors.append(f"rule {r['id']}: applies in {code!r}, which no listed rule file defines")
    return errors


Q_UNRULED_ALL = """
MATCH (st:Store)-[:HAS_RACK]->(:Rack)-[:COOLS]->(u:Unit)-[:HOLDS]->(b:Batch)-[:OF]->(p:Product)
WHERE NOT EXISTS { (p)-[:IN]->(:Category)-[:REQUIRES]->(:Requirement)-[:APPLIES_IN]->(:Jurisdiction)<-[:IN_COUNTRY]-(st) }
RETURN st.id AS site, st.country AS country, u.id AS unit, b.id AS batch, p.name AS product ORDER BY unit, batch
"""
Q_NO_SENSOR = """
MATCH (u:Unit) WHERE NOT EXISTS { (u)-[:MONITORED_BY]->(:Sensor) } RETURN u.id AS unit ORDER BY unit
"""
Q_SUPERVISORS = "MATCH (s:Supervisor) RETURN s.id AS id ORDER BY id"


def gaps(conn) -> list[str]:
    """What the built graph can't protect yet. Each is a fact about the fleet, not an error in the file."""
    from coldguard import decide as core
    out = [f"{r['unit']} holds {r['batch']} {r['product']}, which has no temperature rule in {r['country']} "
           f"(site {r['site']}): every change to {r['unit']} will be held for a person"
           for r in conn.execute(Q_UNRULED_ALL).fetchall()]
    out += [f"{r['unit']} has no independent sensor: only configuration drift can be watched, not its temperature"
            for r in conn.execute(Q_NO_SENSOR).fetchall()]
    for s in conn.execute(Q_SUPERVISORS).fetchall():
        b = conn.execute(core.Q_BYPASS, {"target": s["id"]}).fetchall()
        if b:
            out.append(f"{s['id']} is reachable without passing a gateway: {' -> '.join(b[0]['path'])} (C9); "
                       f"firewall it so only the gateway can reach it")
    return out
