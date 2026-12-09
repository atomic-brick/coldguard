"""Regression tests for four flaws from the Dec 9 audit list (#8, #11, #14, #17), fixed Dec 9.

 8 a stock change (restock, confirm_removal) was not in the keyed audit chain, so deleting one went unnoticed
11 the first audit key, which can rewrite the whole chain, was stored next to the live key
14 a defrost interval of 0 (scheduled defrost off) passed every check
17 a maintenance window that runs past midnight never matched, so changes in it were always held
"""

from datetime import datetime

import pytest

from coldguard import audit, graphio, store
from coldguard import decide as core
from coldguard.decide import Proposal, decide, in_window, restock
from coldguard.sim.emulator import make_controller

THU = datetime(2026, 12, 10, 7, 30)      # inside H1's window (Mon/Thu 07:00-09:00)
EKC = "EKC 202 (emulated)"
DRINKS = {"id": "B22", "product": "Canned drinks", "qty": 900, "qty_unit": "cans", "value": 540}


@pytest.fixture
def conn(tmp_path):
    c = graphio.connect(tmp_path / "store")
    graphio.load_seed(c, store.SEED.read_text(encoding="utf-8"))
    yield c
    c.close()


def _setpoint(conn, chain, sp):
    cur = make_controller({"unit_id": "U07", "address": 1, "kind": "blood_fridge", "model": EKC, "setpoint_c": 4.0}).cfg
    d = decide(conn, Proposal("P3", "set_setpoint", "H1", "U07", {"setpoint_c": sp}, THU), current=cur)
    core.record(conn, d, applied=False, audit=chain)


def test_stock_changes_are_in_the_audit_chain(conn, tmp_path):
    chain = audit.Chain(tmp_path / "audit")
    _setpoint(conn, chain, 20.0)
    restock(conn, "U07", remove=["B17"], person="P3", at=THU, add=DRINKS, audit=chain)
    core.confirm_removal(conn, "U07", person="P5", at=THU, audit=chain)
    _setpoint(conn, chain, 4.5)
    ok, msg = audit.verify(conn, chain.key0)
    assert ok and msg == "4 entries verified", msg


def test_deleting_a_stock_record_breaks_the_chain(conn, tmp_path):
    chain = audit.Chain(tmp_path / "audit")
    _setpoint(conn, chain, 20.0)
    restock(conn, "U07", remove=["B17"], person="P3", at=THU, add=DRINKS, audit=chain)
    _setpoint(conn, chain, 4.5)
    conn.execute("MATCH (c:Change {source: 'inventory'}) DETACH DELETE c")
    ok, msg = audit.verify(conn, chain.key0)
    assert not ok and "sequence gap at 2" in msg, msg


def test_editing_a_stock_record_breaks_the_chain(conn, tmp_path):
    chain = audit.Chain(tmp_path / "audit")
    restock(conn, "U07", remove=["B17"], person="P3", at=THU, add=DRINKS, audit=chain)
    conn.execute("MATCH (c:Change {source: 'inventory'}) SET c.headline = 'restock on U08 by P3'")
    ok, msg = audit.verify(conn, chain.key0)
    assert not ok and "hash mismatch" in msg, msg


def _defrost(conn, interval):
    cur = make_controller({"unit_id": "U07", "address": 1, "kind": "blood_fridge", "model": EKC, "setpoint_c": 4.0}).cfg
    return decide(conn, Proposal("P3", "set_defrost_schedule", "H1", "U07", {"defrost_interval_min": interval}, THU),
                  current=cur)


def test_switching_scheduled_defrost_off_is_held_for_a_person(conn):
    d = _defrost(conn, 0)
    r2 = next(c for c in d.checks if c.id == "R2")
    assert r2.outcome == "AMBER" and "turns scheduled defrost off" in r2.reason and d.verdict in ("HOLD", "BLOCK")
    assert next(c for c in _defrost(conn, -5).checks if c.id == "R2").outcome == "RED"
    assert next(c for c in _defrost(conn, 480).checks if c.id == "R2").outcome == "GREEN"


NIGHT = {"days": ["Sat"], "start": "23:00", "end": "02:00"}


@pytest.mark.parametrize("at, inside", [
    (datetime(2026, 12, 12, 23, 30), True),     # Sat 23:30
    (datetime(2026, 12, 13, 1, 59), True),      # Sun 01:59, the Saturday window still running
    (datetime(2026, 12, 13, 2, 0), False),      # Sun 02:00, ended
    (datetime(2026, 12, 13, 23, 30), False),    # Sun 23:30: the window starts on Saturdays only
    (datetime(2026, 12, 12, 22, 59), False),    # Sat 22:59, not started
    (datetime(2026, 12, 12, 1, 0), False),      # Sat 01:00 belongs to a Friday-night window, which there isn't
])
def test_a_window_can_run_past_midnight(at, inside):
    assert in_window(NIGHT, at) is inside


def test_a_daytime_window_is_unchanged():
    day = {"days": ["Thu"], "start": "07:00", "end": "09:00"}
    assert in_window(day, THU) and not in_window(day, datetime(2026, 12, 10, 9, 0))


def test_the_first_key_is_kept_outside_the_chains_folder(tmp_path, monkeypatch):
    """#11: key_0 lets anyone rewrite the whole log, so it isn't written next to the live key."""
    monkeypatch.delenv("COLDGUARD_AUDITOR_DIR", raising=False)
    chain = audit.Chain(tmp_path / "audit" / "site")
    assert list((tmp_path / "audit" / "site").iterdir()) == [tmp_path / "audit" / "site" / "audit_state.json"]
    assert audit.key0_path(chain.dir) == tmp_path / "auditor" / "site" / "audit_key0.hex"
    monkeypatch.setenv("COLDGUARD_AUDITOR_DIR", str(tmp_path / "usb"))
    other = audit.Chain(tmp_path / "audit" / "other")
    assert (tmp_path / "usb" / "other" / "audit_key0.hex").read_text() == other.key0.hex()
