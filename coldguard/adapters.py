"""Controller adapters: the one place that knows how to talk to a controller.

ColdGuard's checks work on named parameters (setpoint_c, defrost_max_min, ...), never on register numbers or a
vendor's protocol. An adapter turns those names into a particular device's reads and writes, so a new controller
family (OpenPLC on Day 6, a real vendor protocol later) is one new class and the checks don't change. Keeping
hardware behind a small interface is the adapter pattern in E. White, Making Embedded Systems (2nd ed.), ch. 2.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from coldguard.protocols import modbus
from coldguard.protocols.registers import BY_NAME, REGISTERS, decode, encode
from coldguard.sim.controller import STATES

CONFIG_REGS = [r for r in REGISTERS if r.address < 9]           # the writable configuration block
INT_PARAMS = ("defrost_interval_min", "defrost_max_min", "alarm_delay_min", "comp_min_off_min", "alarm_enabled")


@runtime_checkable
class ControllerAdapter(Protocol):
    def read_config(self, address: int) -> dict: ...
    def read_live(self, address: int) -> dict: ...
    def write_param(self, address: int, name: str, value: float) -> None: ...
    def close(self) -> None: ...


class ModbusAdapter:
    """Modbus TCP, with the register map in `protocols.registers` (the emulated EKC/XR controllers)."""

    def __init__(self, endpoint: str, timeout: float = 5.0):
        host, port = endpoint.split(":")
        self.client = modbus.ModbusClient(host, int(port), timeout=timeout)

    def read_config(self, address: int) -> dict:
        raw = self.client.read_holding(address, 0, len(CONFIG_REGS))
        vals = {r.name: decode(r, v) for r, v in zip(CONFIG_REGS, raw)}
        for k in INT_PARAMS:
            vals[k] = int(vals[k])
        return vals

    def read_live(self, address: int) -> dict:
        air_raw, state, alarm, comp = self.client.read_holding(address, 100, 4)
        return {"reported_air_c": decode(BY_NAME["reported_air_c"], air_raw), "state": STATES[state],
                "alarm": bool(alarm), "compressor": bool(comp)}

    def write_param(self, address: int, name: str, value: float) -> None:
        reg = BY_NAME[name]
        if reg.address >= len(CONFIG_REGS):
            raise ValueError(f"{name} is not a writable configuration parameter")
        self.client.write_single(address, reg.address, encode(reg, float(value)))

    def close(self) -> None:
        self.client.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def adapter_for(kind: str, endpoint: str) -> ControllerAdapter:
    if kind == "modbus":
        return ModbusAdapter(endpoint)
    raise ValueError(f"no adapter for {kind!r}")
