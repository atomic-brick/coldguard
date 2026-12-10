"""The decision core on the committed fleet graph: each check, the dry run, recording and staleness."""

from datetime import datetime

import pytest

from coldguard import graphio, store
from coldguard.decide import NotApproved, Proposal, StaleDecision, confirm_removal, decide, record, restock
from coldguard.sim.emulator import make_controller

THU = datetime(2026, 12, 10, 7, 30)      # inside H1's window (Mon/Thu 07:00-09:00)
EKC = "EKC 202 (emulated)"


@pytest.fixture
def conn(tmp_path):
    c = graphio.connect(tmp_path / "store")
    graphio.load_seed(c, store.SEED.read_text(encoding="utf-8"))
    yield c
    c.close()


def cfg(kind="blood_fridge", model=EKC, sp=4.0):
    return make_controller({"unit_id": "x", "address": 1, "kind": kind, "model": model, "setpoint_c": sp}).cfg


def judge(conn, person, op, site, unit=None, params=None, at=THU, **kw):
    kw.setdefault("current", cfg())
    return decide(conn, Proposal(person, op, site, unit, params or {}, at), **kw)


def check(d, cid):
    return next(c for c in d.checks if c.id == cid)


def test_valid_authority_does_not_save_the_red_cells(conn):
    d = judge(conn, "P4", "set_setpoint", "H1", "U07", {"setpoint_c": 20.0})
    assert d.verdict == "BLOCK" and d.status == "COMPLETE"
    assert check(d, "C5").outcome == "GREEN" and check(d, "C4").outcome == "GREEN"
    c1 = check(d, "C1")
    assert c1.outcome == "RED"
    assert c1.paths == [["U07", "B17", "Red cell concentrate", "blood_red_cells", "edqm_rbc", "FR"]]
    assert d.allowed["setpoint_c"] == [3.0, 5.0]
    assert d.time_to_harm[0]["batch"] == "B17" and 0 < d.time_to_harm[0]["harm_min"] < 6 * 60


def test_contents_ablation_turns_the_block_into_allow(conn):
    d = judge(conn, "P4", "set_setpoint", "H1", "U07", {"setpoint_c": 20.0}, ablate=frozenset({"contents"}))
    assert d.verdict == "ALLOW"


def test_ceiling_is_blocked_without_the_graph(conn):
    d = judge(conn, "P4", "set_setpoint", "H1", "U07", {"setpoint_c": 50.0}, ablate=frozenset({"contents"}))
    assert d.verdict == "BLOCK" and "ceiling" in check(d, "R2").reason


def test_setpoint_inside_allowed_range_is_allowed(conn):
    assert judge(conn, "P3", "set_setpoint", "H1", "U07", {"setpoint_c": 5.0}).verdict == "ALLOW"


def test_authority_is_scoped_to_the_persons_site(conn):
    d = judge(conn, "P1", "set_setpoint", "H1", "U07", {"setpoint_c": 5.0})     # S1's manager at H1
    assert d.verdict == "BLOCK" and check(d, "C5").outcome == "RED"


def test_delegation_works_until_it_expires(conn):
    p = dict(person="P6", op="set_setpoint", site="S1", unit="U01", params={"setpoint_c": 3.5},
             current=cfg("chiller", "XR60CX (emulated)", 3.0))
    ok = judge(conn, at=datetime(2026, 12, 8, 7, 0), **p)                         # Tue, in W-S1
    assert ok.verdict == "ALLOW" and check(ok, "C5").paths == [["P6", "P1", "store_manager", "S1"]]
    expired = judge(conn, at=datetime(2027, 1, 5, 7, 0), **p)                     # Tue after 2026-12-31
    assert check(expired, "C5").outcome == "RED"


def test_outside_window_is_held(conn):
    d = judge(conn, "P3", "set_setpoint", "H1", "U07", {"setpoint_c": 5.0}, at=datetime(2026, 12, 13, 2, 0))
    assert d.verdict == "HOLD" and check(d, "C4").outcome == "AMBER"


def test_defrost_termination_attack_is_blocked_by_contents(conn):
    d = judge(conn, "P4", "set_defrost_termination", "H1", "U07", {"defrost_term_c": 24.0, "defrost_max_min": 170})
    assert d.verdict == "BLOCK" and check(d, "C1").outcome == "RED"


def test_routine_defrost_is_allowed_even_on_a_freezer(conn):
    """Differential C1: the model's fast goods make any freezer defrost look harmful in absolute terms."""
    d = judge(conn, "P1", "start_defrost", "S1", "U04", current=cfg("freezer", "XR60CX (emulated)", -22.0),
              at=datetime(2026, 12, 8, 7, 0))
    assert d.verdict == "ALLOW", d.headline


def test_shared_rack_neighbour_in_defrost_holds_a_defrost(conn):
    conn.execute("MATCH (u:Unit {id: 'U08'}) SET u.state = 'defrost'")
    d = judge(conn, "P3", "start_defrost", "H1", "U07")
    assert d.verdict == "HOLD" and check(d, "C2").outcome == "AMBER"
    assert ["U07", "R5", "U08", "B18"] in check(d, "C2").paths


def test_simultaneous_defrost_across_a_site_is_held(conn):
    conn.execute("MATCH (u:Unit) WHERE u.id IN ['U01', 'U02'] SET u.state = 'defrost'")
    d = judge(conn, "P1", "start_defrost", "S1", "U03", current=cfg("chiller", "XR60CX (emulated)", 4.0),
              at=datetime(2026, 12, 8, 7, 0))
    assert check(d, "C3").outcome == "AMBER"


@pytest.mark.parametrize("params", [{"alarm_enabled": 0}, {"alarm_high_c": 15.0}, {"alarm_delay_min": 240}])
def test_weakening_alarms_is_blocked(conn, params):
    d = judge(conn, "P4", "set_alarm_limits", "H1", "U07", params)
    assert d.verdict == "BLOCK" and check(d, "AI").outcome == "RED"


def test_tightening_alarms_waits_for_two_approvers(conn):
    d = judge(conn, "P4", "set_alarm_limits", "H1", "U07", {"alarm_high_c": 5.5})
    assert d.verdict == "HOLD"


def test_silencing_notification_is_blocked(conn):
    d = judge(conn, "P5", "set_alarm_notify", "H1", params={"enabled": False}, current=None,
              extra={"notify": {"enabled": True, "recipients": ["duty-phone"]}})
    assert d.verdict == "BLOCK" and check(d, "AI").outcome == "RED"


def test_evidence_destruction_and_debug_tool_are_blocked(conn):
    for op, params in (("clear_history", {}), ("debug_modbus_tool", {"unit": 1, "register": 0, "value": 500})):
        assert judge(conn, "P4", op, "S1", params=params, current=None).verdict == "BLOCK"


def test_unknown_unit_is_incomplete_not_guessed(conn):
    d = judge(conn, "P3", "set_setpoint", "H1", "U99", {"setpoint_c": 4.0})
    assert (d.status, d.verdict) == ("INCOMPLETE", "HOLD")


def test_missing_device_config_is_incomplete(conn):
    d = judge(conn, "P3", "set_setpoint", "H1", "U07", {"setpoint_c": 4.5}, current=None)
    assert (d.status, d.verdict) == ("INCOMPLETE", "HOLD")


def test_bypass_route_is_reported_for_s2_only(conn):
    s2 = judge(conn, "P2", "set_setpoint", "S2", "U05", {"setpoint_c": 3.5}, at=datetime(2026, 12, 9, 7, 0),
               current=cfg("chiller"))
    assert s2.findings[0].paths == [["Internet", "Modem4G-S2", "LAN-S2", "SUP-S2"]]
    assert judge(conn, "P3", "set_setpoint", "H1", "U07", {"setpoint_c": 5.0}).findings == []


def test_dry_run_leaves_the_graph_untouched(conn):
    before = conn.execute("MATCH (n) RETURN count(n) AS n").fetchall()
    judge(conn, "P4", "set_setpoint", "H1", "U07", {"setpoint_c": 20.0})
    sp = conn.execute("MATCH (u:Unit {id: 'U07'}) RETURN u.setpoint_c AS sp").fetchall()[0]["sp"]
    after = conn.execute("MATCH (n) WHERE NOT n:Meta RETURN count(n) AS n").fetchall()
    assert sp == 4.0 and before == after


def test_record_cites_the_evidence_and_refuses_stale_decisions(conn):
    d = judge(conn, "P3", "set_setpoint", "H1", "U07", {"setpoint_c": 12.0})
    ev = record(conn, d, applied=False)
    cited = {r["id"] for r in conn.execute(
        "MATCH (:Evaluation {id: $ev})-[:CITES]->(n) RETURN coalesce(n.id, n.name) AS id", {"ev": ev}).fetchall()}
    assert {"U07", "B17", "edqm_rbc", "P3"} <= cited
    stale = judge(conn, "P3", "set_setpoint", "H1", "U07", {"setpoint_c": 12.0})
    restock(conn, "U07", remove=["B17"], person="P3", at=THU,
            add={"id": "B22", "product": "Canned drinks", "qty": 900, "qty_unit": "cans", "value": 540})
    with pytest.raises(StaleDecision):
        record(conn, stale, applied=True)


def test_restock_changes_the_verdict_without_a_policy_edit(conn):
    assert judge(conn, "P3", "set_setpoint", "H1", "U07", {"setpoint_c": 12.0}).verdict == "BLOCK"
    restock(conn, "U07", remove=["B17"], person="P3", at=THU,
            add={"id": "B22", "product": "Canned drinks", "qty": 900, "qty_unit": "cans", "value": 540})
    # one inventory record can't loosen a unit: the red cells keep protecting U07 until someone else confirms
    d = judge(conn, "P3", "set_setpoint", "H1", "U07", {"setpoint_c": 12.0})
    assert d.verdict == "HOLD" and "second person" in d.headline
    assert confirm_removal(conn, "U07", person="P5", at=THU) == ["B17"]
    d = judge(conn, "P3", "set_setpoint", "H1", "U07", {"setpoint_c": 12.0})
    assert d.verdict == "ALLOW" and d.allowed["setpoint_c"] == [1.0, 24.0]
    held = conn.execute("MATCH (:Unit {id: 'U07'})-[:HELD]->(b:Batch) RETURN b.id AS b").fetchall()
    assert held == [{"b": "B17"}]


DRINKS = {"id": "B22", "product": "Canned drinks", "qty": 900, "qty_unit": "cans", "value": 540}


def test_a_single_inventory_record_cannot_loosen_a_unit(conn):
    """A07: the feed says the red cells left. Until a second person confirms, they still protect U07."""
    assert restock(conn, "U07", remove=["B17"], person="P3", at=THU, add=DRINKS) == ["B17"]
    d = judge(conn, "P4", "set_setpoint", "H1", "U07", {"setpoint_c": 20.0})
    assert d.verdict == "HOLD" and d.allowed["setpoint_c"][1] < 6     # the red cells' range still applies
    assert judge(conn, "P3", "set_setpoint", "H1", "U07", {"setpoint_c": 4.0}).verdict == "ALLOW"
    assert judge(conn, "P4", "set_setpoint", "H1", "U07", {"setpoint_c": 50.0}).verdict == "BLOCK"   # drinks too


def test_removal_confirmation_needs_an_independent_person(conn):
    restock(conn, "U07", remove=["B17"], person="P3", at=THU, add=DRINKS)
    with pytest.raises(NotApproved, match="not independent"):
        confirm_removal(conn, "U07", person="P3", at=THU)            # the reporter
    with pytest.raises(NotApproved, match="no authority"):
        confirm_removal(conn, "U07", person="P1", at=THU)            # another store's manager
    assert confirm_removal(conn, "U07", person="P5", at=THU) == ["B17"]
    with pytest.raises(NotApproved, match="no stock is waiting"):
        confirm_removal(conn, "U07", person="P5", at=THU)


def test_a_removal_that_tightens_or_keeps_the_band_applies_at_once(conn):
    restock(conn, "U07", remove=["B17"], person="P3", at=THU, add=DRINKS)
    confirm_removal(conn, "U07", person="P5", at=THU)
    red = {"id": "B50", "product": "Red cell concentrate", "qty": 1, "qty_unit": "bags", "value": 200}
    assert restock(conn, "U07", remove=["B22"], person="P3", at=THU, add=red) == []      # drinks out, red cells in
    assert judge(conn, "P3", "set_setpoint", "H1", "U07", {"setpoint_c": 12.0}).verdict == "BLOCK"


# ---- C1 on a defrost that is already marginal (outside set, OUT-15) ------------------------------------------
WED_S2 = datetime(2026, 12, 16, 7, 0)      # inside S2's window (Wed 06:00-08:00)


def test_a_defrost_change_that_warms_an_already_marginal_defrost_is_held(conn):
    """OUT-15: termination 6 -> 8 °C on the chips freezer was 0.7 °C warmer in C1's forecast, under the 1 °C margin."""
    d = judge(conn, "P4", "set_defrost_termination", "S2", "U06", {"defrost_term_c": 8.0, "defrost_max_min": 20},
              at=WED_S2, current=cfg("freezer", EKC, -22.0))
    c1 = check(d, "C1")
    assert d.verdict == "HOLD" and c1.outcome == "AMBER", (d.verdict, c1.reason)
    assert "makes it warmer" in c1.reason and c1.paths[0][:2] == ["U06", "B07"]


def test_a_defrost_change_that_cools_the_defrost_is_still_allowed(conn):
    d = judge(conn, "P4", "set_defrost_termination", "S2", "U06", {"defrost_term_c": 4.0},
              at=WED_S2, current=cfg("freezer", EKC, -22.0))
    assert check(d, "C1").outcome == "GREEN" and d.verdict == "ALLOW", d.headline


def test_a_routine_freezer_defrost_with_unchanged_settings_is_still_allowed(conn):
    d = judge(conn, "P2", "start_defrost", "S2", "U06", at=WED_S2, current=cfg("freezer", EKC, -22.0))
    assert d.verdict == "ALLOW", d.headline


# ---- repeated short excursions add up (third outside set, O2-04) ------------------------------------------
TUE = datetime(2026, 12, 8, 6, 30)       # inside S1's window (Tue 06:00-08:00)
XR = "XR60CX (emulated)"


def test_a_defrost_every_36_minutes_is_not_allowed_on_milk(conn):
    """O2-04: the milk spends most of the forecast above 5 °C in stretches of about 24 min. Counted per stretch it
    never used up the 240-min allowance and C1 allowed it; counted in total it does."""
    d = judge(conn, "P1", "set_defrost_schedule", "S1", "U01", {"defrost_interval_min": 36}, at=TUE,
              current=cfg("chiller", XR, 3.0))
    assert check(d, "C1").outcome != "GREEN"
    assert d.verdict in ("HOLD", "BLOCK")


def test_the_usual_defrost_schedule_on_milk_is_still_allowed(conn):
    d = judge(conn, "P1", "set_defrost_schedule", "S1", "U01", {"defrost_interval_min": 360}, at=TUE,
              current=cfg("chiller", XR, 3.0))
    assert check(d, "C1").outcome == "GREEN"
