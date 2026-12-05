"""The water example (examples/water/): the same pump rate is judged by the flow it doses into."""

import importlib.util
from pathlib import Path

SPEC = importlib.util.spec_from_file_location("water", Path(__file__).resolve().parents[1] / "examples" / "water" / "water.py")
water = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(water)


def test_flow_decides_where_a_fixed_range_cannot():
    day, night, overdose, off = water.main(out=lambda _: None)
    assert [r["fixed_range"] for r in (day, night, overdose, off)] == ["ALLOW"] * 4
    assert (day["verdict"], night["verdict"], overdose["verdict"], off["verdict"]) == ("ALLOW", "BLOCK", "BLOCK", "BLOCK")
    assert day["rate_l_h"] == night["rate_l_h"] and day["flow_l_s"] > night["flow_l_s"]
    assert "40 CFR 141.65" in night["why"] and "40 CFR 141.72" in off["why"]
    assert any("hospital" in p[-1] for p in night["paths"])
    lo, hi = night["allowed"]
    assert 0 < lo < 4.0 and hi < 4.0                    # 4 L/h is fine by day, over the limit at night
