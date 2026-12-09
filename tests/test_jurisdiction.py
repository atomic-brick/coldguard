"""Per-country rules and loading your own fleet: data/fleet/demo.json, data/rules/*.json, coldguard/onboard.py.

Each site names its country and each rule names the countries it applies in, so the same product can carry a
different limit in two stores. Stock with no rule in its site's country is held for a person, never allowed by
default. A fleet file is checked before it is built, and the built graph reports what ColdGuard can't protect.
"""

import json
from datetime import datetime
from pathlib import Path

import pytest

from coldguard import cli, fleet, graphio, onboard, store
from coldguard.decide import Proposal, decide, restock
from coldguard.fleetchecks import policy_check
from coldguard.sim.emulator import make_controller

ROOT = Path(__file__).resolve().parents[1]
THU = datetime(2026, 12, 10, 7, 30)      # inside H1's window (Mon/Thu 07:00-09:00)
EKC = "EKC 202 (emulated)"


@pytest.fixture
def conn(tmp_path):
    c = graphio.connect(tmp_path / "store")
    graphio.load_seed(c, store.SEED.read_text(encoding="utf-8"))
    yield c
    c.close()


def _setpoint(conn, unit, sp, person="P3", site="H1"):
    cur = make_controller({"unit_id": unit, "address": 1, "kind": "blood_fridge", "model": EKC, "setpoint_c": 4.0}).cfg
    return decide(conn, Proposal(person, "set_setpoint", site, unit, {"setpoint_c": sp}, THU), current=cur)


def test_milk_is_held_to_its_own_countrys_limit():
    rules = {r["id"]: r for r in fleet.RULES}
    assert rules["fda_cold_hold"]["applies_in"] == ["US"] and rules["fda_cold_hold"]["max_c"] == 5.0
    assert rules["uk_chill"]["applies_in"] == ["GB-ENG"] and rules["uk_chill"]["max_c"] == 8.0
    countries = {s["id"]: s["country"] for s in fleet.SITES}
    assert countries == {"S1": "US", "S2": "GB-ENG", "H1": "FR"}


def test_stock_with_no_rule_in_its_country_is_held_for_a_person(conn):
    # France has no vaccine rule in the graph (the US one is CDC guidance): a vaccine stocked in the French
    # hospital can't be judged on its contents, so even a harmless setpoint waits for a person.
    restock(conn, "U07", remove=[], person="P3", at=THU,
            add={"id": "B40", "product": "Influenza vaccine", "qty": 10, "qty_unit": "doses", "value": 120})
    d = _setpoint(conn, "U07", 4.5)
    c1 = next(c for c in d.checks if c.id == "C1")
    assert c1.outcome == "AMBER" and d.verdict == "HOLD"
    assert "B40 Influenza vaccine" in c1.reason and "no temperature rule" in c1.reason and "FR" in c1.reason
    assert c1.paths == [["U07", "B40", "Influenza vaccine", "FR"]]


def test_a_rule_breach_is_still_blocked_when_other_stock_has_no_rule(conn):
    restock(conn, "U07", remove=[], person="P3", at=THU,
            add={"id": "B40", "product": "Influenza vaccine", "qty": 10, "qty_unit": "doses", "value": 120})
    d = _setpoint(conn, "U07", 20.0)
    assert d.verdict == "BLOCK" and next(c for c in d.checks if c.id == "C1").outcome == "RED"


def test_the_evidence_path_ends_at_the_country(conn):
    d = _setpoint(conn, "U07", 20.0)
    c1 = next(c for c in d.checks if c.id == "C1")
    assert c1.paths[0] == ["U07", "B17", "Red cell concentrate", "blood_red_cells", "edqm_rbc", "FR"]


def test_a_policy_that_drops_a_rule_from_a_country_weakens_it(conn):
    policy = (ROOT / "examples" / "policy_current.cypher").read_text(encoding="utf-8")
    line = ('MERGE (j:Jurisdiction {code: "GB-ENG"}) WITH j MATCH (q:Requirement {id: "uk_quick_frozen"}) '
            'CREATE (q)-[:APPLIES_IN]->(j);\n')
    assert line in policy
    r = policy_check(conn, policy.replace(line, ""))
    assert r["verdict"] == "HOLD" and "uk_quick_frozen no longer applies in GB-ENG" in r["weakens"]
    assert policy_check(conn, policy)["verdict"] == "ALLOW"


def _file(tmp_path, change) -> Path:
    d = json.loads(fleet.DEMO_FLEET.read_text(encoding="utf-8"))
    d["rules"] = [str((fleet.DEMO_FLEET.parent / r).resolve()) for r in d["rules"]]
    change(d)
    p = tmp_path / "fleet.json"
    p.write_text(json.dumps(d), encoding="utf-8")
    return p


def test_the_demo_fleet_file_is_consistent():
    assert onboard.validate(fleet.DATA, fleet.JURISDICTIONS, fleet.RULES) == []


@pytest.mark.parametrize("change, expected", [
    (lambda d: d["batches"].append({"id": "B99", "unit": "U01", "product": "Mystery", "qty": 1, "qty_unit": "x",
                                    "value_eur": 1}), "batch B99: unknown product 'Mystery'"),
    (lambda d: d["units"][0].update(rack="R9"), "unit U01: unknown rack R9"),
    (lambda d: d["units"][0].update(controller_model="ACME 1"), "unit U01: controller model 'ACME 1' is not one"),
    (lambda d: d["sites"][0].update(country="DE"), "site S1: no rule file for its country 'DE'"),
    (lambda d: d["batches"].append(dict(d["batches"][0])), "batches: id B01 is used more than once"),
])
def test_a_broken_fleet_file_is_refused_before_building(tmp_path, change, expected):
    data, js, rules = fleet.read(_file(tmp_path, change))
    assert any(e.startswith(expected) for e in onboard.validate(data, js, rules)), onboard.validate(data, js, rules)


def test_build_fleet_checks_and_reports_gaps(tmp_path, capsys):
    p = _file(tmp_path, lambda d: d["batches"].append(
        {"id": "B60", "unit": "U05", "product": "Influenza vaccine", "qty": 5, "qty_unit": "doses", "value_eur": 60}))
    try:
        assert cli.main(["build-fleet", "--fleet", str(p), "--out", str(tmp_path / "out")]) == 0
    finally:
        fleet.load(fleet.DEMO_FLEET)                   # the rest of the suite uses the demo fleet
    out = capsys.readouterr().out
    assert (tmp_path / "out" / "fleet.rl").exists() and (tmp_path / "out" / "fleet_seed.cypher").exists()
    assert "B60 Influenza vaccine, which has no temperature rule in GB-ENG" in out
    assert "U05 has no independent sensor" in out
    assert "SUP-S2 is reachable without passing a gateway" in out


def test_your_own_fleet_needs_an_output_folder(tmp_path, capsys):
    assert cli.main(["build-fleet", "--fleet", str(fleet.DEMO_FLEET)]) == 2
    assert "give --out DIR" in capsys.readouterr().out
