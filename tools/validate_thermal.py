"""Compare the thermal model with a published measurement of a real fridge whose power was cut.

    python tools/validate_thermal.py

No fitting: the `blood_fridge` preset runs with the parameters ColdGuard uses, from a 4 °C setpoint, with cooling
off. The measurement (NIST IR 7900, Table 4) is quoted, with its page, in docs/research/quotes.json (ids in
MEASURED) and checked by tools/check_quotes.py. Results and what they mean: docs/VALIDATION.md. The supermarket
presets (`chiller`, `freezer`) are our assumptions and are not compared with any measurement here.

Room temperature is not stated in the source, so the case runs at 20, 22 and 24 °C.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from coldguard.sim import thermal as th  # noqa: E402

AMBIENTS = (20.0, 22.0, 24.0)

MEASURED = {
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


def nist(t_amb: float, setpoint_c: float = 4.0) -> dict:
    m = MEASURED["nist_small_pharma"]
    run = _run(th.BLOOD_FRIDGE, th.steady_state(th.BLOOD_FRIDGE, setpoint_c), 600, t_amb)
    minutes = next(i + 1 for i, s in enumerate(run) if s.t_goods > m["limit_c"])
    return {"minutes_to_limit": minutes, "within_measured": m["first_min"] <= minutes <= m["last_min"]}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    v = MEASURED["nist_small_pharma"]
    print("NIST small pharmaceutical fridge, unplugged (preset 'blood_fridge')")
    print(f"   measured: vials above {v['limit_c']:g} °C after {v['first_min']} to {v['last_min']} min")
    for a in AMBIENTS:
        r = nist(a)
        print(f"   model, room {a:g} °C, setpoint 4 °C: above {v['limit_c']:g} °C after {r['minutes_to_limit']} min "
              f"({'within' if r['within_measured'] else 'outside'} the measured range)")
    print("Measurement republished courtesy of the National Institute of Standards and Technology.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
