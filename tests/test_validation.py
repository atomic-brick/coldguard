"""The thermal model against a published measurement (tools/validate_thermal.py, docs/VALIDATION.md).

The model is not fitted to it. What ColdGuard relies on is the direction: the medical fridge must never cross 8 °C
later than the measured fridge did, or time-to-harm would come too late. The supermarket presets are our
assumptions and have no measurement to test against.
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


def test_medical_fridge_crosses_8c_no_later_than_nist():
    for a in vt.AMBIENTS:
        assert vt.nist(a)["minutes_to_limit"] <= vt.MEASURED["nist_small_pharma"]["last_min"]
