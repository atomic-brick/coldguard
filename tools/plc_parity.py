"""Compare the OpenPLC controller (plc/refrigeration.st) with the emulated controller on the same plant.

    python tools/plc_parity.py [--unit U07] [--hours 12] [--endpoint 127.0.0.1:502]

Both start from the same state and configuration; the script prints compressor cycles, defrosts, alarms and
the air and goods temperature range for each, and the largest goods-temperature difference."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from coldguard import store  # noqa: E402
from coldguard.sim.emulator import TICK_S, make_controller  # noqa: E402
from coldguard.sim.plc import PLCController  # noqa: E402


def trace(ctl, hours, setpoint=None):
    if setpoint is not None:
        ctl.set_param("setpoint_c", setpoint)
    out, last, starts, defrosts, prev_state = [], False, 0, 0, ctl.state
    for _ in range(int(hours * 3600 / TICK_S)):
        ctl.tick(TICK_S)
        starts += ctl.compressor and not last
        defrosts += ctl.state == "defrost" and prev_state != "defrost"
        last, prev_state = ctl.compressor, ctl.state
        out.append((ctl.true_air_c, ctl.goods_c, ctl.alarm_active))
    air = [a for a, _, _ in out]
    goods = [g for _, g, _ in out]
    return {"compressor_starts": starts, "defrosts": defrosts, "alarm_ticks": sum(al for _, _, al in out),
            "air": (round(min(air), 2), round(max(air), 2)), "goods": (round(min(goods), 2), round(max(goods), 2))}, goods


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--unit", default="U07")
    ap.add_argument("--hours", type=float, default=12)
    ap.add_argument("--endpoint", default="127.0.0.1:502")
    ap.add_argument("--setpoint", type=float, default=None, help="change the setpoint at the start")
    a = ap.parse_args()
    spec = next(u for s in store.devices().values() for u in s["units"] if u["unit_id"] == a.unit)
    emu = make_controller(spec)
    plc = PLCController(spec, a.endpoint)          # starts with the same defrost phase as the emulator
    try:
        e, eg = trace(emu, a.hours, a.setpoint)
        p, pg = trace(plc, a.hours, a.setpoint)
    finally:
        plc.close()
    print(f"{a.unit}, {a.hours:g} h, setpoint {a.setpoint if a.setpoint is not None else spec['setpoint_c']}°C")
    for k in e:
        print(f"  {k:<18} emulated {str(e[k]):<16} OpenPLC {p[k]}")
    diff = max(abs(x - y) for x, y in zip(eg, pg))
    print(f"  largest goods-temperature difference: {diff:.2f}°C")
    return 0


if __name__ == "__main__":
    sys.exit(main())
