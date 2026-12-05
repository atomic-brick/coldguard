"""Case-controller Modbus register map, shared by the emulator, the gateway and the watchdog.

Each writable register maps to a controller parameter and to the ColdGuard operation class that a write
to it represents (see policy_seed.cypher). Temperatures are signed 16-bit, scaled by 10.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Reg:
    address: int
    name: str
    operation: str | None   # None = read-only
    scale: int = 10
    signed: bool = True


REGISTERS = [
    Reg(0, "setpoint_c", "set_setpoint"),
    Reg(1, "diff_c", "set_setpoint"),
    Reg(2, "defrost_interval_min", "set_defrost_schedule", scale=1, signed=False),
    Reg(3, "defrost_max_min", "set_defrost_termination", scale=1, signed=False),
    Reg(4, "defrost_term_c", "set_defrost_termination"),
    Reg(5, "alarm_high_c", "set_alarm_limits"),
    Reg(6, "alarm_delay_min", "set_alarm_limits", scale=1, signed=False),
    Reg(7, "alarm_enabled", "set_alarm_limits", scale=1, signed=False),
    Reg(8, "comp_min_off_min", "set_setpoint", scale=1, signed=False),
    Reg(9, "cmd_start_defrost", "start_defrost", scale=1, signed=False),
    Reg(100, "reported_air_c", None),
    Reg(101, "state", None, scale=1, signed=False),
    Reg(102, "alarm_active", None, scale=1, signed=False),
    Reg(103, "compressor", None, scale=1, signed=False),
]
BY_ADDRESS = {r.address: r for r in REGISTERS}
BY_NAME = {r.name: r for r in REGISTERS}


def encode(reg: Reg, value: float) -> int:
    return int(round(float(value) * reg.scale)) & 0xFFFF


def decode(reg: Reg, raw: int) -> float:
    v = raw - 0x10000 if reg.signed and raw & 0x8000 else raw
    return v / reg.scale if reg.scale != 1 else v
