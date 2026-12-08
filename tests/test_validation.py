"""The thermal model against published measurements (tools/validate_thermal.py, docs/VALIDATION.md).

The model is not accurate: it warms 2 to 9 times faster than real cases. What ColdGuard relies on is the
direction: it must never warm slower than the measurements, or time-to-harm would come too late. These tests
fail if a change to the model makes it slower than any measured case.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import validate_thermal as vt  # noqa: E402


def test_every_measurement_is_quoted():
    ids = {q["id"] for q in json.loads((ROOT / "docs/research/quotes.json").read_text(encoding="utf-8"))["quotes"]}
    for m in vt.MEASURED.values():
        assert set(m["quotes"]) <= ids


def test_open_case_warms_no_slower_than_ornl():
    for a in vt.AMBIENTS:
        assert vt.ornl(a)["minutes_to_end_goods"] <= vt.MEASURED["ornl_open_mt"]["minutes"]


def test_freezer_warms_no_slower_than_nrel():
    for a in vt.AMBIENTS:
        assert vt.nrel(a)["rise_c_per_h"] >= vt.MEASURED["nrel_frozen_reach_in"]["rise_c_per_h"]


def test_medical_fridge_crosses_8c_no_later_than_nist():
    for a in vt.AMBIENTS:
        assert vt.nist(a)["minutes_to_limit"] <= vt.MEASURED["nist_small_pharma"]["last_min"]
