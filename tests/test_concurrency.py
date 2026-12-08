"""A change that reaches a controller is never left out of the graph (audit F1, Dec 9).

Each site had its own lock, but all sites share one graph and one revision. A write could reach a controller
and then fail to be recorded because another site (or an inventory update) moved the revision in between: the
controller and the graph disagreed, and the watchdog later reverted a legitimate change as a "bypass".

These tests drive the interleavings deterministically: the first write's `apply` blocks on an event, or makes
the competing graph write itself, so no timing sleeps decide the outcome.
"""

import threading
from datetime import datetime

from coldguard import decide as core
from coldguard import scenes

WEDNESDAY = datetime(2026, 12, 9, 7, 30)      # inside S2's maintenance window (W-S2)


def _change_of(worker, evaluation: str) -> dict:
    rows = worker.call(lambda c: c.execute(
        "MATCH (e:Evaluation {id: $ev})-[:OF]->(c:Change) RETURN c.status AS status, e.verdict AS verdict",
        {"ev": evaluation}).fetchall())
    return dict(rows[0]) if rows else {}


def _graph_setpoint(worker, unit: str):
    return worker.call(lambda c: c.execute("MATCH (u:Unit {id: $u}) RETURN u.setpoint_c AS v",
                                           {"u": unit}).fetchall())[0]["v"]


def _writer(site, unit: str, value: float, before=None):
    """An apply() that writes the setpoint upstream, after running `before` (the competing event)."""
    def apply():
        if before:
            before()
        status, r = site._up("POST", f"/api/units/{unit}/params", {"setpoint_c": value})
        assert status == 200, r
        return r
    return apply


def test_two_sites_writing_at_once_never_leave_a_controller_change_unrecorded():
    with scenes.environment("conc-sites") as env:
        fleet, gw, worker = env.fleet, env.gw, env.worker
        h1, s2 = gw.sites["H1"], gw.sites["S2"]
        s2.clock = lambda: WEDNESDAY
        in_apply, release = threading.Event(), threading.Event()
        out: dict = {}

        def held_open():                       # H1's write reaches its controller slowly
            in_apply.set()
            release.wait(10)

        def run(name, site, person, unit, value, before=None):
            try:
                out[name] = site.guarded(person, "set_setpoint", unit, {"setpoint_c": value},
                                         _writer(site, unit, value, before))[0]
            except Exception as e:             # noqa: BLE001 - the test reports what went wrong
                out[name] = e

        t1 = threading.Thread(target=run, args=("H1", h1, "P3", "U07", 4.5, held_open))
        t1.start()
        assert in_apply.wait(10)
        t2 = threading.Thread(target=run, args=("S2", s2, "P2", "U05", 3.5))
        t2.start()
        t2.join(1.0)
        s2_waited = t2.is_alive()              # S2 must not decide and record while H1's write is in flight
        release.set()
        t1.join(20)
        t2.join(20)

        for name, unit, value in (("H1", "U07", 4.5), ("S2", "U05", 3.5)):
            d = out[name]
            assert isinstance(d, core.Decision), f"{name}: {d!r}"
            assert d.verdict == "ALLOW", f"{name}: {d.headline}"
            assert _change_of(worker, d.evaluation_id)["status"] == "applied"
            assert _graph_setpoint(worker, unit) == value       # the graph agrees with the controller
        assert s2_waited


def test_an_inventory_update_during_a_write_is_judged_before_the_write_is_kept():
    with scenes.environment("conc-stock-same") as env:
        gw, worker = env.gw, env.worker
        h1 = gw.sites["H1"]

        def restock():                         # another red-cell batch arrives while the write is in flight
            worker.call(core.restock, "U07", remove=[], person="P3", at=scenes.SCENE_TIME,
                        add={"id": "B90", "product": "Red cell concentrate", "qty": 10, "qty_unit": "bags",
                             "value": 2000})

        d, _ = h1.guarded("P3", "set_setpoint", "U07", {"setpoint_c": 4.5}, _writer(h1, "U07", 4.5, restock))
        assert d.verdict == "ALLOW", d.headline        # judged again with B90 in the unit: still allowed
        assert _change_of(worker, d.evaluation_id)["status"] == "applied"
        assert _graph_setpoint(worker, "U07") == 4.5
        assert any("B90" in str(path) for c in d.checks for path in c.paths)   # the verdict saw the new stock


def test_a_write_the_new_stock_forbids_is_undone_at_once_and_reported():
    with scenes.environment("conc-stock-flip") as env:
        fleet, gw, worker = env.fleet, env.gw, env.worker
        h1 = gw.sites["H1"]
        before = scenes._setpoint_on_device(fleet.sites["H1"], 1)

        def restock():                         # plasma (−80..−25 °C) lands in U07 while the write is in flight
            worker.call(core.restock, "U07", remove=[], person="P3", at=scenes.SCENE_TIME,
                        add={"id": "B91", "product": "Fresh frozen plasma", "qty": 5, "qty_unit": "units",
                             "value": 300})

        try:
            h1.guarded("P3", "set_setpoint", "U07", {"setpoint_c": 4.5}, _writer(h1, "U07", 4.5, restock))
            raised = None
        except Exception as e:                 # noqa: BLE001
            raised = e
        assert raised is not None and getattr(raised, "status", None) == 409, repr(raised)
        assert "judged again" in str(raised.body) and "restored" in str(raised.body)
        assert scenes._setpoint_on_device(fleet.sites["H1"], 1) == before       # the controller is put back
        assert _graph_setpoint(worker, "U07") == before                          # and the graph never moved
        last = worker.call(lambda c: c.execute(
            "MATCH (e:Evaluation)-[:OF]->(c:Change {op: 'set_setpoint'})-[:ON]->(:Unit {id: 'U07'}) "
            "RETURN c.status AS status, e.verdict AS verdict ORDER BY e.id DESC LIMIT 1").fetchall())[0]
        assert last["status"] == "undone" and last["verdict"] != "ALLOW"          # the audit trail says what happened


def test_an_approved_change_overtaken_by_new_stock_is_undone_not_left_unrecorded():
    with scenes.environment("conc-approve") as env:
        fleet, gw, worker = env.fleet, env.gw, env.worker
        h1 = gw.sites["H1"]
        h1.clock = lambda: datetime(2026, 12, 13, 2, 0)      # Sunday, outside W-H1: 4.5 °C on U07 is HELD
        before = scenes._setpoint_on_device(fleet.sites["H1"], 1)

        def restock():                         # plasma lands in U07 between the approval and the record
            worker.call(core.restock, "U07", remove=[], person="P3", at=scenes.SCENE_TIME,
                        add={"id": "B92", "product": "Fresh frozen plasma", "qty": 5, "qty_unit": "units",
                             "value": 300})

        d, _ = h1.guarded("P3", "set_setpoint", "U07", {"setpoint_c": 4.5}, _writer(h1, "U07", 4.5, restock))
        assert d.verdict == "HOLD", d.headline
        try:
            h1.approve(d.evaluation_id, "P5", "planned")
            raised = None
        except core.StaleDecision as e:
            raised = e
        assert raised is not None and "undone" in str(raised)
        assert scenes._setpoint_on_device(fleet.sites["H1"], 1) == before
        assert _graph_setpoint(worker, "U07") == before
        assert d.evaluation_id not in h1.held                                    # it must be submitted again
