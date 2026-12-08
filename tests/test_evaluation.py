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
