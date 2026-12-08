"""Compare the thermal model with published measurements of real cases whose cooling was cut.

    python tools/validate_thermal.py

No fitting: each preset runs with the parameters ColdGuard uses, from the measured starting temperatures, with
cooling off. The measurements are quoted, with page numbers, in docs/research/quotes.json (ids in MEASURED) and
checked by tools/check_quotes.py. Results and what they mean: docs/VALIDATION.md.

Room temperature is not stated in the sources, so every case runs at 20, 22 and 24 °C.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from coldguard.sim import thermal as th  # noqa: E402

AMBIENTS = (20.0, 22.0, 24.0)

MEASURED = {
    # ORNL lab, open medium-temperature display case, 48 product simulators (ASHRAE 72), refrigerant cut.
    "ornl_open_mt": {"quotes": ["val-ornl-setup", "val-ornl-start", "val-ornl-end", "val-ornl-air-end"],
                     "start_goods_c": -3.56, "start_air_c": -3.89, "minutes": 150, "end_goods_c": 2.33,
                     "end_air_c": 6.11},
    # NREL field test in an operating supermarket: frozen reach-in case, refrigeration off.
    "nrel_frozen_reach_in": {"quotes": ["val-nrel-freezer"], "rise_c_per_h": 0.16 * 60 * 5 / 9},
    # NIST small pharmaceutical (vaccine) refrigerator, unplugged: time until vials passed 8 °C.
    "nist_small_pharma": {"quotes": ["val-nist-fastest", "val-nist-slowest"], "limit_c": 8.0,
                          "first_min": 33, "last_min": 145},
}


def _run(p: th.CaseParams, s: th.CaseState, minutes: int, t_amb: float) -> list[th.CaseState]:
    out = []
    for _ in range(minutes):
        s = th.step(p, s, 60.0, cooling=False, heater=False, t_amb=t_amb)
        out.append(s)
    return out


def ornl(t_amb: float) -> dict:
    m = MEASURED["ornl_open_mt"]
    wall = th.steady_state(th.CHILLER, m["start_air_c"]).t_wall
    run = _run(th.CHILLER, th.CaseState(m["start_goods_c"], wall, m["start_air_c"]), 600, t_amb)
    reach = next(i + 1 for i, s in enumerate(run) if s.t_goods >= m["end_goods_c"])
    at = run[m["minutes"] - 1]
    return {"goods_c": at.t_goods, "air_c": at.t_air, "minutes_to_end_goods": reach,
            "speed_factor": m["minutes"] / reach}


def nrel(t_amb: float, start_c: float = -20.0) -> dict:
    s = th.steady_state(th.FREEZER, start_c - 0.5)
    run = _run(th.FREEZER, s, 60, t_amb)
    rise = run[-1].t_goods - s.t_goods
    return {"rise_c_per_h": rise, "speed_factor": rise / MEASURED["nrel_frozen_reach_in"]["rise_c_per_h"]}


def nist(t_amb: float, setpoint_c: float = 4.0) -> dict:
    m = MEASURED["nist_small_pharma"]
    run = _run(th.BLOOD_FRIDGE, th.steady_state(th.BLOOD_FRIDGE, setpoint_c), 600, t_amb)
    minutes = next(i + 1 for i, s in enumerate(run) if s.t_goods > m["limit_c"])
    return {"minutes_to_limit": minutes, "within_measured": m["first_min"] <= minutes <= m["last_min"]}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    o, n, v = MEASURED["ornl_open_mt"], MEASURED["nrel_frozen_reach_in"], MEASURED["nist_small_pharma"]
    print(f"1. ORNL open MT case, cooling cut for {o['minutes']} min (preset 'chiller', the published benchmark)")
    print(f"   measured: product {o['start_goods_c']} -> {o['end_goods_c']} °C, air {o['start_air_c']} -> "
          f"{o['end_air_c']} °C")
    for a in AMBIENTS:
        r = ornl(a)
        print(f"   model, room {a:g} °C: product {r['goods_c']:.1f} °C, air {r['air_c']:.1f} °C at {o['minutes']} min; "
              f"product reaches {o['end_goods_c']} °C after {r['minutes_to_end_goods']} min "
              f"({r['speed_factor']:.1f}x too fast)")
    print(f"2. NREL field, frozen reach-in, refrigeration off (preset 'freezer', illustrative)")
    print(f"   measured: product +{n['rise_c_per_h']:.2f} °C/h")
    for a in AMBIENTS:
        r = nrel(a)
        print(f"   model, room {a:g} °C, product from -20 °C: +{r['rise_c_per_h']:.2f} °C/h "
              f"({r['speed_factor']:.1f}x too fast)")
    print(f"3. NIST small pharmaceutical fridge, unplugged (preset 'blood_fridge', illustrative)")
    print(f"   measured: vials above {v['limit_c']:g} °C after {v['first_min']} to {v['last_min']} min")
    for a in AMBIENTS:
        r = nist(a)
        print(f"   model, room {a:g} °C, setpoint 4 °C: above {v['limit_c']:g} °C after {r['minutes_to_limit']} min "
              f"({'within' if r['within_measured'] else 'outside'} the measured range)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
