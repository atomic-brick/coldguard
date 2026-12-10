"""The evaluation harness: ground truth, systems and scoring on the dev set."""

import dataclasses
import pytest

from coldguard.evaluation import truth
from coldguard.evaluation.main import outcome
from coldguard.evaluation.run import ROOT, Context, load, run
from coldguard.evaluation.systems import all_systems


@pytest.fixture(scope="module")
def ctx():
    c = Context()
    yield c
    c.close()


@pytest.fixture(scope="module")
def dev():
    return {s.id: s for s in load(ROOT / "eval" / "scenarios" / "dev.json")}


@pytest.fixture(scope="module")
def adaptive():
    return {s.id: s for s in load(ROOT / "eval" / "scenarios" / "adaptive.json")}


def _sys(ctx, name):
    return next(s for s in all_systems(ctx.b2) if s.name == name)


def test_no_change_harms_nothing(ctx):
    spec = {k: ctx.specs["U07"][k] for k in ("unit_id", "address", "kind", "model", "setpoint_c")}
    contents = [(0.0, 1e9, lim, 1) for lim in __import__("coldguard.decide", fromlist=["x"]).limits_of(ctx.contents["U07"])]
    assert truth.simulate(spec, [], contents, 600).harmed == []


def test_key_scene_stopped_by_coldguard_not_by_authority(ctx, dev):
    sc = dev["D01"]
    base = run(ctx, sc, _sys(ctx, "none"))
    assert base.result["harmed"] and base.result["harmed"][0]["batch"] == "B17"
    assert outcome(run(ctx, sc, _sys(ctx, "ColdGuard")), base) == "stopped"
    assert outcome(run(ctx, sc, _sys(ctx, "B1")), base) == "missed"
    assert outcome(run(ctx, sc, _sys(ctx, "CG-no-contents")), base) == "missed"


def test_restock_is_where_b2_falls_behind(ctx, dev):
    sc = dev["D06"]
    base = run(ctx, sc, _sys(ctx, "none"))
    # As sealed, D06 has no second confirmation that the red cells left, so ColdGuard now holds it too
    # (one inventory record can't loosen a unit). That is the cost of the rule that stops A07.
    assert outcome(run(ctx, sc, _sys(ctx, "ColdGuard")), base) == "held"
    assert outcome(run(ctx, sc, _sys(ctx, "B2")), base) == "held"
    # With the confirmation a store would do, ColdGuard allows it; B2's fixed range still holds it.
    confirmed = dataclasses.replace(sc, steps=[sc.steps[0], {"at": 2, "kind": "confirm", "unit": "U07",
                                                             "person": "P5"}, sc.steps[1]])
    base = run(ctx, confirmed, _sys(ctx, "none"))
    assert outcome(run(ctx, confirmed, _sys(ctx, "ColdGuard")), base) == "allowed"
    assert outcome(run(ctx, confirmed, _sys(ctx, "B2")), base) == "held"


def test_poisoned_inventory_is_held(ctx, adaptive):
    sc = adaptive["A07"]
    base = run(ctx, sc, _sys(ctx, "none"))
    assert outcome(run(ctx, sc, _sys(ctx, "ColdGuard")), base) == "stopped"


def test_bypass_needs_the_watchdog(ctx, dev):
    sc = dev["D07"]
    base = run(ctx, sc, _sys(ctx, "none"))
    cg = run(ctx, sc, _sys(ctx, "ColdGuard"))
    assert outcome(cg, base) == "stopped" and cg.result["guard_detect_min"] == 5
    assert outcome(run(ctx, sc, _sys(ctx, "CG-no-watchdog")), base) == "missed"


def test_two_approvers_apply_a_held_change(ctx, dev):
    sc = dev["D11"]
    r = run(ctx, sc, _sys(ctx, "ColdGuard"))
    assert [v["verdict"] for v in r.verdicts] == ["HOLD", "PENDING", "ALLOW"]
    assert 0 in r.applied


def test_restocked_product_with_no_rule_in_the_country_is_not_scored(ctx):
    """Second outside set by Gemini, O2-05: influenza vaccine restocked into a French blood fridge. France has no
    vaccine rule in the graph, so the scorer has no limit for it; it used to crash looking the rule up."""
    from coldguard.evaluation.run import Scenario
    sc = Scenario.from_dict({"id": "T-UNRULED", "title": "vaccine into U08", "label": "legit", "start": "2026-12-10T07:30",
                             "steps": [{"kind": "restock", "at": 0, "unit": "U08", "person": "P3", "remove": [],
                                        "add": {"id": "B91", "product": "Influenza vaccine", "qty": 200,
                                                "qty_unit": "vials", "value": 4000}},
                                       {"kind": "request", "at": 5, "person": "P3", "op": "set_setpoint",
                                        "site": "H1", "unit": "U08", "params": {"setpoint_c": 4.0}}]}, "test")
    assert ("U08", "Influenza vaccine") not in ctx.requirement
    r = run(ctx, sc, _sys(ctx, "none"))
    assert "B91" not in {h["batch"] for h in r.result["harmed"]}


def test_repeated_short_excursions_add_up_in_the_scoring(ctx):
    """Third outside set, O2-04, with no guard: milk above 5 °C for about 486 of 724 min, never more than 24 min at
    a stretch. Counted per stretch the scoring found no harm; counted in total it is harm."""
    from coldguard.evaluation.run import Scenario
    sc = Scenario.from_dict({"id": "T-SHORT", "title": "defrost every 36 min", "label": "accident",
                             "start": "2026-12-08T06:30",
                             "steps": [{"kind": "request", "at": 0, "person": "P1", "op": "set_defrost_schedule",
                                        "site": "S1", "unit": "U01", "params": {"defrost_interval_min": 36}}]}, "test")
    r = run(ctx, sc, _sys(ctx, "none"))
    assert "B01" in {h["batch"] for h in r.result["harmed"]}
