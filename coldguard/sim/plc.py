"""A unit whose controller is a real OpenPLC Runtime running plc/refrigeration.st (hardware-in-the-loop).

The PLC does the control: thermostat, defrost cycle, alarm, restart delay, and holds the configuration in its
Modbus registers. This class is the plant around it: ColdGuard's thermal model plays the fridge. Each tick it
writes what the sensors would read and the plant clock, waits until the PLC has scanned them (it echoes the
clock), reads the compressor and heater outputs, and steps the physics with them.

It offers the same attributes as CaseController, so a SiteEmulator can hold it in place of an emulated
controller: the supervisor, the gateway and the watchdog then reach the real PLC through the site's normal
paths, and the PLC's own Modbus port is the route around them (the bypass).
"""

from __future__ import annotations

import threading
import time
from dataclasses import asdict

from coldguard.protocols.modbus import ModbusClient
from coldguard.protocols.registers import BY_NAME, REGISTERS, decode, encode
from coldguard.sim import thermal
from coldguard.sim.controller import MODELS, STATES, Config
from coldguard.sim.emulator import ALARM_HIGH

CONFIG_REGS = [r for r in REGISTERS if r.address < 9]
PLANT_AIR, PLANT_WALL, PLANT_CLOCK, DRIP, HOLDOFF, COMMISSION, START_SINCE_DEFROST = 110, 111, 112, 113, 114, 115, 116
SCAN_WAIT_S = 2.0


class PLCUnavailable(RuntimeError):
    pass


class PLCController:
    def __init__(self, spec: dict, endpoint: str, t_amb: float = 22.0):
        self.unit_id, self.address = spec["unit_id"], spec["address"]
        self.model = MODELS[spec["model"]]
        self.params = thermal.PRESETS[spec["kind"]]
        self.t_amb, self.endpoint = t_amb, endpoint
        self.report_override = self.sensor_override = None
        self.cfg_shown = None
        self.sim_time_s = 0.0
        self.state, self.compressor, self.heater, self.alarm_active = "cooling", False, False, False
        self._case = thermal.steady_state(self.params, float(spec["setpoint_c"]))
        # the emulated controllers stagger their defrosts by Modbus address; the PLC starts the same way
        interval = self.model.defaults["defrost_interval_min"] * 60
        self._since_defrost_s = float((self.address * 97 * 60) % max(interval, 1))
        self._clock = 0
        self._lock = threading.Lock()
        host, port = endpoint.rsplit(":", 1)
        try:
            self._m = ModbusClient(host, int(port), timeout=3.0)
        except OSError as e:
            raise PLCUnavailable(f"no OpenPLC Modbus server at {endpoint}: {e}") from None
        defaults = Config(setpoint_c=float(spec["setpoint_c"]), alarm_high_c=ALARM_HIGH[spec["kind"]])
        for k, v in self.model.defaults.items():
            if k != "alarm_high_c":
                setattr(defaults, k, v)
        self._local = defaults                     # parameters the PLC doesn't hold (drip, hold-off)
        self.commission(defaults)

    # ---- Modbus to the PLC ------------------------------------------------------------------------
    def _read(self, address: int, count: int) -> list[int]:
        with self._lock:
            return self._m.read_holding(1, address, count)

    def _write(self, address: int, values: list[int]) -> None:
        with self._lock:
            self._m.write_multiple(1, address, [v & 0xFFFF for v in values])

    def commission(self, cfg: Config) -> None:
        """Load the configuration and the plant's starting state, as an installer would."""
        self._write(0, [encode(r, float(getattr(cfg, r.name))) for r in CONFIG_REGS] + [0])
        self._write(PLANT_AIR, [encode(BY_NAME["setpoint_c"], self._case.t_air),
                                encode(BY_NAME["setpoint_c"], self._case.t_wall), self._clock,
                                cfg.drip_min, cfg.alarm_after_defrost_min, 1, int(self._since_defrost_s // 60)])
        deadline = time.monotonic() + SCAN_WAIT_S
        while self._read(COMMISSION, 1)[0] != 0:       # the program clears it once it has reset
            if time.monotonic() > deadline:
                raise PLCUnavailable(f"OpenPLC at {self.endpoint} is not running the ColdGuard program")
            time.sleep(0.005)

    def close(self) -> None:
        self._m.close()

    # ---- what the emulator reads -------------------------------------------------------------------
    @property
    def cfg(self) -> Config:
        raw = self._read(0, len(CONFIG_REGS))
        vals = {r.name: decode(r, v) for r, v in zip(CONFIG_REGS, raw)}
        for k in ("defrost_interval_min", "defrost_max_min", "alarm_delay_min", "comp_min_off_min"):
            vals[k] = int(vals[k])
        vals["alarm_enabled"] = bool(vals["alarm_enabled"])
        return Config(**{**asdict(self._local), **vals})

    @property
    def true_air_c(self) -> float:
        return self._case.t_air

    @property
    def goods_c(self) -> float:
        return self._case.t_goods

    @property
    def reported_air_c(self) -> float:
        return self.report_override if self.report_override is not None else self._case.t_air

    def snapshot(self) -> dict:
        return {"unit_id": self.unit_id, "address": self.address, "model": self.model.name,
                "controller": f"OpenPLC at {self.endpoint}", "state": self.state, "compressor": self.compressor,
                "alarm_active": self.alarm_active, "reported_air_c": round(self.reported_air_c, 2),
                "config": asdict(self.cfg)}

    # ---- commands (the supervisor's path; the PLC's own port has no such checks) ---------------------
    def set_param(self, name: str, value) -> None:
        if name not in BY_NAME or BY_NAME[name].address >= len(CONFIG_REGS):
            raise KeyError(name)
        if name == "setpoint_c" and not (self.model.setpoint_min <= float(value) <= self.model.setpoint_max):
            raise ValueError(f"setpoint outside controller range {self.model.setpoint_min}..{self.model.setpoint_max}")
        if name == "defrost_term_c" and float(value) > self.model.defrost_term_max:
            raise ValueError(f"defrost termination above controller range {self.model.defrost_term_max}")
        if name == "defrost_max_min" and int(value) > self.model.defrost_max_max:
            raise ValueError(f"max defrost time above controller range {self.model.defrost_max_max}")
        reg = BY_NAME[name]
        self._write(reg.address, [encode(reg, float(value))])

    def start_defrost(self) -> None:
        self._write(BY_NAME["cmd_start_defrost"].address, [1])

    # ---- one plant step -----------------------------------------------------------------------------
    def tick(self, dt: float) -> None:
        self._clock = (self._clock + int(round(dt))) & 0xFFFF
        t = BY_NAME["setpoint_c"]
        self._write(PLANT_AIR, [encode(t, self._case.t_air), encode(t, self._case.t_wall), self._clock])
        deadline = time.monotonic() + SCAN_WAIT_S
        while True:                                    # wait for a scan that has seen this clock
            state, alarm, comp, heater, seen = self._read(101, 5)
            if seen == self._clock:
                break
            if time.monotonic() > deadline:
                raise PLCUnavailable(f"OpenPLC at {self.endpoint} did not scan within {SCAN_WAIT_S} s")
            time.sleep(0.002)
        self.state = STATES[state] if state < len(STATES) else "off"
        self.alarm_active, self.compressor, self.heater = bool(alarm), bool(comp), bool(heater)
        self._case = thermal.step(self.params, self._case, dt, cooling=self.compressor, heater=self.heater,
                                  t_amb=self.t_amb)
        self.sim_time_s += dt
