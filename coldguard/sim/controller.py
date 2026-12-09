"""Emulated case controller: thermostat, defrost cycle, alarm, compressor protection.

Two emulated models, named after common controller families. Their defaults and ranges are our own
assumptions for the demo; we don't claim they match any vendor's product:
  - EKC 202 (emulated): defrost every 8 h, max 45 min, terminate at 6°C, setpoint ceiling +50°C,
    compressor min on/off 0 min by default.
  - XR60CX (emulated): defrost every 6 h, max 30 min, terminate at 8°C, setpoint ceiling 110°C,
    anti-short-cycle 1 min.

The controller is deliberately as weak as the real ones: it obeys any parameter write within its own
ceilings, its alarm can be switched off, and its reported temperature can be overridden ("denial-of-view").
Protection is ColdGuard's job, not the controller's.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

from coldguard.sim import thermal

STATES = ("cooling", "defrost", "drip", "off")
STATE_CODE = {name: i for i, name in enumerate(STATES)}


@dataclass(frozen=True)
class ModelSpec:
    name: str
    vendor: str
    setpoint_min: float
    setpoint_max: float
    defrost_term_max: float     # the model's own ceiling for defrost termination temperature
    defrost_max_max: int        # the model's own ceiling for max defrost time (min)
    defaults: dict


EKC202 = ModelSpec(
    name="EKC 202 (emulated)", vendor="Danfoss", setpoint_min=-50.0, setpoint_max=50.0,
    defrost_term_max=25.0, defrost_max_max=180,
    defaults=dict(defrost_interval_min=480, defrost_max_min=45, defrost_term_c=6.0, comp_min_off_min=0,
                  alarm_high_c=8.0, alarm_delay_min=30),
)
XR60CX = ModelSpec(
    name="XR60CX (emulated)", vendor="Dixell", setpoint_min=-55.0, setpoint_max=110.0,
    defrost_term_max=50.0, defrost_max_max=255,
    defaults=dict(defrost_interval_min=360, defrost_max_min=30, defrost_term_c=8.0, comp_min_off_min=1,
                  alarm_high_c=8.0, alarm_delay_min=15),
)
MODELS = {m.name: m for m in (EKC202, XR60CX)}


@dataclass
class Config:
    """Writable parameters (what the web UI / Modbus registers expose)."""
    setpoint_c: float
    diff_c: float = 2.0
    defrost_interval_min: int = 480
    defrost_max_min: int = 45
    defrost_term_c: float = 6.0
    drip_min: int = 5
    alarm_high_c: float = 8.0
    alarm_delay_min: int = 30
    alarm_enabled: bool = True
    comp_min_off_min: int = 0
    alarm_after_defrost_min: int = 60   # alarm held off while the case recovers from a defrost
                                        # (60 min is our modelling choice, not a vendor value)


@dataclass
class CaseController:
    unit_id: str
    address: int                  # Modbus unit id inside the store
    model: ModelSpec
    params: thermal.CaseParams
    cfg: Config
    t_amb: float = 22.0
    state: str = "cooling"
    compressor: bool = False
    alarm_active: bool = False
    report_override: float | None = None   # denial-of-view: what the controller claims
    cfg_shown: Config | None = None          # compromised firmware: the configuration it reports instead
    sensor_override: float | None = None     # evaluation only: an attacker who also spoofs the independent sensor
    sim_time_s: float = 0.0
    _case: thermal.CaseState = field(default=None, repr=False)
    _since_defrost_s: float = 0.0
    _in_state_s: float = 0.0
    _off_since_s: float = 1e9
    _above_alarm_s: float = 0.0
    _forced_defrost: bool = False
    _last_defrost_end_s: float | None = None

    def __post_init__(self):
        if self._case is None:
            self._case = thermal.steady_state(self.params, self.cfg.setpoint_c)

    # ---- readings ----------------------------------------------------------------------------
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
        return {
            "unit_id": self.unit_id, "address": self.address, "model": self.model.name,
            "state": self.state, "compressor": self.compressor, "alarm_active": self.alarm_active,
            "reported_air_c": round(self.reported_air_c, 2), "config": asdict(self.cfg),
        }

    # ---- commands -------------------------------------------------------------------------------
    def set_param(self, name: str, value) -> None:
        if not hasattr(self.cfg, name):
            raise KeyError(name)
        if name == "setpoint_c":
            value = float(value)
            if not (self.model.setpoint_min <= value <= self.model.setpoint_max):
                raise ValueError(f"setpoint outside controller range {self.model.setpoint_min}..{self.model.setpoint_max}")
        if name == "defrost_term_c" and float(value) > self.model.defrost_term_max:
            raise ValueError(f"defrost termination above controller range {self.model.defrost_term_max}")
        if name == "defrost_max_min" and int(value) > self.model.defrost_max_max:
            raise ValueError(f"max defrost time above controller range {self.model.defrost_max_max}")
        current = getattr(self.cfg, name)
        setattr(self.cfg, name, type(current)(value))

    def start_defrost(self) -> None:
        self._forced_defrost = True

    # ---- dynamics -------------------------------------------------------------------------------
    def tick(self, dt: float) -> None:
        """Advance controller logic and physics by dt seconds."""
        c, s = self.cfg, self._case
        self._since_defrost_s += dt
        self._in_state_s += dt

        if self.state in ("cooling", "off"):
            due = c.defrost_interval_min > 0 and self._since_defrost_s >= c.defrost_interval_min * 60
            if due or self._forced_defrost:
                self._enter("defrost")
                self._forced_defrost = False
                self._since_defrost_s = 0.0
        elif self.state == "defrost":
            if s.t_wall >= c.defrost_term_c or self._in_state_s >= c.defrost_max_min * 60:
                self._enter("drip")
        elif self.state == "drip":
            if self._in_state_s >= c.drip_min * 60:
                self._enter("cooling")

        heater = self.state == "defrost"
        if self.state == "cooling":
            want = s.t_air > c.setpoint_c + c.diff_c / 2 or (self.compressor and s.t_air > c.setpoint_c - c.diff_c / 2)
            if want and not self.compressor and self._off_since_s < c.comp_min_off_min * 60:
                want = False  # anti-short-cycle
            self._set_compressor(want, dt)
        else:
            self._set_compressor(False, dt)

        self._case = thermal.step(self.params, s, dt, cooling=self.compressor, heater=heater, t_amb=self.t_amb)
        self.sim_time_s += dt

        recovering = self.state in ("defrost", "drip") or (
            self._last_defrost_end_s is not None and self.sim_time_s - self._last_defrost_end_s < c.alarm_after_defrost_min * 60)
        if self.reported_air_c > c.alarm_high_c and not recovering:
            self._above_alarm_s += dt
        else:
            self._above_alarm_s = 0.0
        self.alarm_active = bool(c.alarm_enabled and self._above_alarm_s >= c.alarm_delay_min * 60)

    def _enter(self, state: str) -> None:
        if self.state == "drip" and state == "cooling":
            self._last_defrost_end_s = self.sim_time_s
        self.state, self._in_state_s = state, 0.0

    def _set_compressor(self, on: bool, dt: float) -> None:
        if self.compressor and not on:
            self._off_since_s = 0.0
        elif not on:
            self._off_since_s += dt
        self.compressor = on
