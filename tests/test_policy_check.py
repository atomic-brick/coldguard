"""C11 compares who may act, not only how risky an operation is and how cold stock must be (audit F5, Dec 9).

Before: `policy_check` compared operation risk levels and category temperature requirements only. A proposed policy
that gave a role another operation, granted someone a role, unscoped a person from their site, extended a delegation
or an AI agent's operations, allowed an operation on another controller model, added a state transition or cut its
wait, widened a maintenance window or dropped an independent sensor came back ALLOW, "no protection weakened".

Each kind of authority fact is compared when the proposed file states it; a file that states none (like
examples/policy_current.cypher) leaves those facts as they are, and is judged as before.
"""

import copy
from pathlib import Path

import pytest

from coldguard import fleet, graphio, store
from coldguard.fleetchecks import policy_check

POLICY = (Path(__file__).resolve().parents[1] / "examples" / "policy_current.cypher").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def conn(tmp_path_factory):
    c = graphio.connect(tmp_path_factory.mktemp("policy") / "store")
    graphio.load_seed(c, store.SEED.read_text(encoding="utf-8"))
    yield c
    c.close()


def lit(v) -> str:
    """A Python value as a Cypher literal."""
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(v)
    if isinstance(v, str):
        return "'" + v.replace("\\", "\\\\").replace("'", "\\'") + "'"
    if isinstance(v, (list, tuple)):
        return "[" + ", ".join(lit(x) for x in v) + "]"
    return "{" + ", ".join(f"{k}: {lit(x)}" for k, x in v.items()) + "}"


def current(conn) -> dict:
    """The fleet's authority facts, restated from fleet.py (and the state machine from the graph)."""
    transitions = conn.execute("MATCH (a:State)-[t:CAN_GO_TO]->(b:State) RETURN a.name AS a, b.name AS b, "
                               "t.event AS event, t.min_interval_min AS wait ORDER BY a, b, event").fetchall()
    return {
        "may_change": [[r, s, list(ops)] for r, s, ops in fleet.MAY_CHANGE],
        "has_role": [[i, r] for i, _, r, _ in fleet.PEOPLE],
        "person_site": [[p, st] for p, st in fleet.PERSON_SITE.items()],
        "delegations": [list(d) for d in fleet.DELEGATIONS],
        "agents": [{"id": i, "for": f, "until": u, "ops": list(ops)} for i, _, f, u, ops in fleet.AGENTS],
        "allowed": [[op, m["name"]] for m in fleet.params()["models"] for op in m["ops"]],
        "transitions": [dict(t) for t in transitions],
        "windows": copy.deepcopy(fleet.WINDOWS),
        "sensors": [list(s) for s in fleet.SENSORS],
    }


def authority_cypher(s: dict) -> str:
    """The authority facts as a policy file section, in the same shape the fleet build writes them."""
    roles = sorted({r for _, r in s["has_role"]} | {r for r, _, _ in s["may_change"]})
    stores = sorted({st for _, st, _ in s["may_change"]} | {st for _, st in s["person_site"]}
                    | {w["site"] for w in s["windows"]})
    out = [
        f"UNWIND {lit(roles)} AS r MERGE (:Role {{name: r}})",
        f"UNWIND {lit(stores)} AS s MERGE (:Store {{id: s}})",
        f"UNWIND {lit([{'id': p, 'role': r} for p, r in s['has_role']])} AS p MATCH (r:Role {{name: p.role}}) "
        f"MERGE (pe:Person {{id: p.id}}) CREATE (pe)-[:HAS_ROLE]->(r)",
        f"UNWIND {lit([{'role': r, 'site': st, 'ops': ops} for r, st, ops in s['may_change']])} AS m "
        f"MATCH (r:Role {{name: m.role}}), (s:Store {{id: m.site}}) CREATE (r)-[:MAY_CHANGE {{ops: m.ops}}]->(s)",
    ]
    if s["person_site"]:
        out.append(f"UNWIND {lit([{'p': p, 's': st} for p, st in s['person_site']])} AS a "
                   f"MATCH (p:Person {{id: a.p}}), (s:Store {{id: a.s}}) CREATE (p)-[:ASSIGNED_TO]->(s)")
    if s["delegations"]:
        out.append(f"UNWIND {lit([{'a': a, 'b': b, 'until': u} for a, b, u in s['delegations']])} AS d "
                   f"MATCH (a:Person {{id: d.a}}), (b:Person {{id: d.b}}) "
                   f"CREATE (a)-[:DELEGATED_BY {{until: date(d.until)}}]->(b)")
    if s["agents"]:
        out.append(f"UNWIND {lit(s['agents'])} AS a MATCH (p:Person {{id: a.for}}) MERGE (ag:Agent {{id: a.id}}) "
                   f"CREATE (ag)-[:ACTS_FOR {{until: date(a.until), ops: a.ops}}]->(p)")
    out.append(f"UNWIND {lit([{'op': o, 'model': m} for o, m in s['allowed']])} AS a "
               f"MERGE (cm:ControllerModel {{name: a.model}}) WITH cm, a MATCH (o:Operation {{name: a.op}}) "
               f"CREATE (o)-[:ALLOWED_FOR]->(cm)")
    out.append(f"UNWIND {lit(s['transitions'])} AS t MERGE (a:State {{name: t.a}}) MERGE (b:State {{name: t.b}}) "
               f"CREATE (a)-[:CAN_GO_TO {{event: t.event, min_interval_min: t.wait}}]->(b)")
    out.append(f"UNWIND {lit(s['windows'])} AS w MATCH (s:Store {{id: w.site}}) "
               f"CREATE (s)-[:HAS_WINDOW]->(:Window {{id: w.id, days: w.days, start: w.start, end: w.end}})")
    if s["sensors"]:
        out.append(f"UNWIND {lit([{'id': i, 'unit': u} for i, u in s['sensors']])} AS x "
                   f"MERGE (u:Unit {{id: x.unit}}) CREATE (u)-[:MONITORED_BY]->(:Sensor {{id: x.id, independent: true}})")
    return "".join(st + ";\n" for st in out)


def proposal(conn, change=None) -> str:
    s = current(conn)
    if change:
        change(s)
    return POLICY + "\n" + authority_cypher(s)


def _transition(s, a, b):
    return next(t for t in s["transitions"] if t["a"] == a and t["b"] == b)


def test_restating_the_current_authority_policy_changes_nothing(conn):
    r = policy_check(conn, proposal(conn))
    assert r["verdict"] == "ALLOW" and not r["weakens"] and not r["tightens"], r
    assert {"role permissions", "roles", "site assignments", "delegations", "agents", "controller allow-lists",
            "state transitions", "maintenance windows", "independent sensors"} <= set(r["compared"])


def test_a_file_without_authority_facts_is_judged_as_before(conn):
    r = policy_check(conn, POLICY)
    assert r["verdict"] == "ALLOW" and not r["weakens"]
    assert r["compared"] == ["operations", "requirements"]


WEAKENINGS = [
    ("a role gains an operation",
     lambda s: s["may_change"][0][2].append("firmware_update"), "store_manager may now firmware_update at S1"),
    ("a person is granted a role",
     lambda s: s["has_role"].append(["P7", "contractor"]), "P7 given role contractor"),
    ("a person is no longer tied to their site",
     lambda s: s["person_site"].remove(["P1", "S1"]), "P1 no longer tied to a site"),
    ("a person is assigned to another site as well",
     lambda s: s["person_site"].append(["P1", "S2"]), "P1 assigned to S2 as well"),
    ("a delegation is extended",
     lambda s: s["delegations"][0].__setitem__(2, "2027-12-31"), "delegation P6 -> P1 extended"),
    ("a new delegation",
     lambda s: s["delegations"].append(["P2", "P1", "2026-12-31"]), "new delegation: P2 acts for P1"),
    ("an AI agent gains an operation",
     lambda s: s["agents"][0]["ops"].append("set_alarm_limits"), "A1 acting for P3 may now set_alarm_limits"),
    ("an AI agent acts for longer",
     lambda s: s["agents"][0].__setitem__("until", "2027-06-30"), "A1 acting for P3 extended"),
    ("an operation is allowed on another controller model",
     lambda s: s["allowed"].append(["debug_modbus_tool", "EKC 202 (emulated)"]),
     "debug_modbus_tool now allowed on EKC 202 (emulated)"),
    ("a state transition is added",
     lambda s: s["transitions"].append({"a": "off", "b": "defrost", "event": "defrost_start", "wait": 0}),
     "new state transition off -> defrost"),
    ("a state transition's wait is cut",
     lambda s: _transition(s, "off", "cooling").__setitem__("wait", 0), "wait before off -> cooling cut 5 -> 0 min"),
    ("a maintenance window is widened",
     lambda s: s["windows"][0].__setitem__("end", "20:00"), "S1 maintenance windows cover 720 more min a week"),
    ("a maintenance window is added",
     lambda s: s["windows"].append({"id": "W-S2b", "site": "S2", "days": ["Sat", "Sun"], "start": "00:00",
                                    "end": "23:59"}), "S2 maintenance windows cover"),
    ("an independent sensor is removed",
     lambda s: s["sensors"].remove(["T-U07", "U07"]), "independent sensor T-U07 removed from U07"),
]


@pytest.mark.parametrize("change, expect", [(c, e) for _, c, e in WEAKENINGS], ids=[n for n, _, _ in WEAKENINGS])
def test_an_authority_weakening_is_held(conn, change, expect):
    r = policy_check(conn, proposal(conn, change))
    assert r["verdict"] == "HOLD", r
    assert any(expect in w for w in r["weakens"]), r["weakens"]


def test_narrowing_authority_is_a_tightening(conn):
    def narrow(s):
        s["may_change"][0][2].remove("set_defrost_schedule")       # store managers at S1 lose an operation
        s["delegations"][0][2] = "2026-12-20"                       # P6's delegation ends earlier
        s["agents"][0]["ops"].remove("start_defrost")               # A1 loses an operation
        s["sensors"].append(["T-U05", "U05"])                       # a sensor is added
        _transition(s, "off", "cooling")["wait"] = 10               # a longer wait
    r = policy_check(conn, proposal(conn, narrow))
    assert r["verdict"] == "ALLOW" and not r["weakens"], r["weakens"]
    assert len(r["tightens"]) == 5, r["tightens"]


# ---- a kind declared but empty (outside review, Dec 9) -----------------------------------------------------------
# Empty kinds used to be read as "not stated": a file with no site assignments at all left them unjudged, though a
# person with no assignment may act wherever their role reaches. A file can now declare a kind, and it is compared
# as empty; a kind neither stated nor declared is reported as one the file must leave unchanged.
def declared(*kinds) -> str:
    return f"CREATE (:PolicyScope {{states: {lit(list(kinds))}}});\n"


def test_declaring_site_assignments_empty_is_held(conn):
    r = policy_check(conn, proposal(conn, lambda s: s["person_site"].clear()) + declared("site assignments"))
    assert r["verdict"] == "HOLD", r
    assert any("no longer tied to a site" in w for w in r["weakens"]), r["weakens"]
    assert "site assignments" in r["compared"] and "site assignments" not in r["unchanged"]


def test_declaring_sensors_empty_is_held(conn):
    r = policy_check(conn, proposal(conn, lambda s: s["sensors"].clear()) + declared("independent sensors"))
    assert r["verdict"] == "HOLD" and any("independent sensor T-U07 removed from U07" in w for w in r["weakens"])


def test_an_undeclared_empty_kind_is_reported_as_left_unchanged(conn):
    r = policy_check(conn, proposal(conn, lambda s: s["person_site"].clear()))
    assert "site assignments" in r["unchanged"] and "site assignments" not in r["compared"]


def test_a_misspelled_declaration_is_held_not_skipped(conn):
    r = policy_check(conn, proposal(conn) + declared("site assignment"))
    assert r["verdict"] == "HOLD" and any("not a kind of fact C11 knows" in w for w in r["weakens"]), r


def test_restating_everything_leaves_nothing_unchanged(conn):
    assert policy_check(conn, proposal(conn))["unchanged"] == []
