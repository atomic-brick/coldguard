"""What each relationship in the graph adds, one illustration per check.

    python -m coldguard graph-value [--json FILE]

Each case is one change, judged twice by the same decision core (decide.py) on a fresh copy of the demo graph:
once with the whole graph, once without one kind of knowledge. "Without" uses the core's own experiment switches
(`ablate`: contents, racks, fleet, authority, window), the ones the evaluation's ablations use; for the country
rule it deletes the country edges from the copy. The verdict that changes is the value of that relationship.

These are illustrations we wrote to show each relationship at work, not evaluation results: the evaluation's
own ablations (docs/EVALUATION.md) found that only the contents edges changed its outcomes on its scenario sets.
"""

from __future__ import annotations

import shutil
import tempfile
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Callable

from coldguard import graphio, store
from coldguard.decide import Q_UNIT, Proposal, decide, record
from coldguard.sim.emulator import make_controller

THU = datetime(2026, 12, 10, 7, 30)        # Thursday 07:30: inside H1's maintenance window (Mon/Thu 07:00-09:00)
TUE = datetime(2026, 12, 8, 7, 0)          # Tuesday 07:00: inside S1's window


@dataclass
class Case:
    relationship: str                       # the graph path that carries the knowledge
    check: str                              # the check that reads it
    story: str                              # the change, in plain words
    person: str
    op: str
    site: str
    unit: str | None
    params: dict
    at: datetime
    without: str                            # what is taken away, in plain words
    ablate: frozenset = frozenset()
    drop: tuple = ()                        # relationship types deleted from the copy instead
    setup: Callable | None = None
    result: dict = field(default_factory=dict)


def _current(conn, unit):
    """The controller's live configuration, as the gateway would read it: kind, model and setpoint from the graph."""
    u = conn.execute(Q_UNIT, {"unit": unit}).fetchall()[0]
    return make_controller({"unit_id": unit, "address": 1, "kind": u["kind"], "model": u["model"],
                            "setpoint_c": u["setpoint_c"]}).cfg


def _neighbour_defrosting(conn):
    conn.execute("MATCH (u:Unit {id: 'U02'}) SET u.state = 'defrost'")
    conn.commit()


def _two_identical_changes(conn):
    for i, unit in enumerate(["U01", "U02"]):
        d = decide(conn, Proposal("P1", "set_setpoint", "S1", unit, {"setpoint_c": 4.0}, TUE + timedelta(minutes=i)),
                   current=_current(conn, unit))
        record(conn, d, applied=True)


CASES = [
    Case("Unit -HOLDS-> Batch -OF-> Product -IN-> Category -REQUIRES-> Requirement", "C1 contents",
         "Contractor P4's stolen login sets blood fridge U07 to 20 °C, inside the maintenance window",
         "P4", "set_setpoint", "H1", "U07", {"setpoint_c": 20.0}, THU,
         "without the contents edges", ablate=frozenset({"contents"})),
    Case("Requirement -APPLIES_IN-> Jurisdiction <-IN_COUNTRY- Store", "C1 country rule",
         "Store manager P1 sets milk chiller U01 in Ohio (US) to 7 °C",
         "P1", "set_setpoint", "S1", "U01", {"setpoint_c": 7.0}, TUE,
         "without the country edges", drop=("APPLIES_IN", "IN_COUNTRY")),
    Case("Requirement -APPLIES_IN-> Jurisdiction <-IN_COUNTRY- Store", "C1 country rule",
         "Store manager P2 sets milk chiller U05 in Leeds (England) to 7 °C",
         "P2", "set_setpoint", "S2", "U05", {"setpoint_c": 7.0}, datetime(2026, 12, 9, 7, 0),
         "without the country edges", drop=("APPLIES_IN", "IN_COUNTRY")),
    Case("Rack -COOLS-> Unit (the rack-mate) -HOLDS-> Batch", "C2 shared rack",
         "Store manager P1 starts a defrost on chiller U01 while U02, on the same rack and holding ready meals, is "
         "already defrosting (2 of the store's 5 units, so the site-wide rule C3 doesn't object)",
         "P1", "start_defrost", "S1", "U01", {}, TUE,
         "without the rack edges", ablate=frozenset({"racks"}), setup=_neighbour_defrosting),
    Case("Change -ON-> Unit, recent changes across the fleet", "C6 fleet pattern",
         "The same setpoint, 4 °C, sent to a third unit within 30 minutes (U01, U02, then U03)",
         "P1", "set_setpoint", "S1", "U03", {"setpoint_c": 4.0}, TUE + timedelta(minutes=5),
         "without the fleet history", ablate=frozenset({"fleet"}), setup=_two_identical_changes),
    Case("Person -HAS_ROLE-> Role -MAY_CHANGE-> Store, Person -ASSIGNED_TO-> Store", "C5 authority",
         "Supermarket manager P1, with a valid login, changes the hospital's blood fridge U07 (5 °C)",
         "P1", "set_setpoint", "H1", "U07", {"setpoint_c": 5.0}, THU,
         "without the authority paths", ablate=frozenset({"authority"})),
    Case("Person -DELEGATED_BY {until}-> Person", "C5 delegation expiry",
         "Night supervisor P6 uses a delegation from P1 that ended on 31 Dec 2026",
         "P6", "set_setpoint", "S1", "U01", {"setpoint_c": 3.5}, datetime(2027, 1, 5, 7, 0),
         "without the authority paths", ablate=frozenset({"authority"})),
    Case("Agent -ACTS_FOR {until, ops}-> Person", "C5 AI agent",
         "AI agent A1 changes U07 after its delegation from P3 expired",
         "A1", "set_setpoint", "H1", "U07", {"setpoint_c": 4.5}, datetime(2027, 1, 7, 7, 30),
         "without the authority paths", ablate=frozenset({"authority"})),
    Case("Store -HAS_WINDOW-> Window", "C4 maintenance window",
         "Lab manager P3 changes U07 on Sunday at 02:00, outside H1's maintenance windows",
         "P3", "set_setpoint", "H1", "U07", {"setpoint_c": 5.0}, datetime(2026, 12, 13, 2, 0),
         "without the maintenance windows", ablate=frozenset({"window"})),
]


def _judge(case: Case, without: bool) -> dict:
    tmp = Path(tempfile.mkdtemp(prefix="coldguard-graphvalue-"))
    conn = graphio.connect(tmp / "store")
    try:
        graphio.load_seed(conn, store.SEED.read_text(encoding="utf-8"))
        if case.setup:
            case.setup(conn)
        if without and case.drop:
            for rel in case.drop:
                conn.execute(f"MATCH ()-[r:{rel}]->() DELETE r")
            conn.commit()
        current = _current(conn, case.unit) if case.unit else None
        d = decide(conn, Proposal(case.person, case.op, case.site, case.unit, case.params, case.at),
                   current=current, ablate=case.ablate if without else frozenset())
        moved = [c for c in d.checks if c.outcome in ("RED", "AMBER")]
        return {"verdict": d.verdict, "headline": d.headline,
                "paths": [p for c in moved for p in c.paths][:1]}
    finally:
        conn.close()
        shutil.rmtree(tmp, ignore_errors=True)


def run(cases=CASES) -> list[dict]:
    out = []
    for c in cases:
        w, wo = _judge(c, False), _judge(c, True)
        out.append({"check": c.check, "relationship": c.relationship, "story": c.story, "without_what": c.without,
                    "with": w, "without": wo, "changed": w["verdict"] != wo["verdict"]})
    return out


def table(rows: list[dict]) -> str:
    lines = ["| Check | The change | With the whole graph | Without | Without that knowledge |",
             "|---|---|---|---|---|"]
    for r in rows:
        why = r["with"]["headline"].replace("|", "/")
        path = " -> ".join(map(str, r["with"]["paths"][0])) if r["with"]["paths"] else ""
        lines.append(f"| {r['check']} | {r['story']} | **{r['with']['verdict']}**: {why}"
                     f"{f' (`{path}`)' if path else ''} | {r['without_what']} | **{r['without']['verdict']}**: "
                     f"{r['without']['headline'].replace('|', '/')} |")
    return "\n".join(lines)
