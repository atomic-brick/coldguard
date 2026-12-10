"""Ground truth: what the stock actually goes through, simulated with no guard in the loop.

Each compared system decides which changes reach the controllers (and when the watchdog undoes them). This
module replays exactly those changes on fresh emulated controllers, using the same controller logic and
thermal model as the emulator, for the scenario plus a 12-hour horizon, and reports which batches passed
their limits and when the controller's own high-temperature alarm would have fired (baseline B0).

Harm is counted the way C1 counts it, differentially: a batch is harmed by the scenario only if a run with no
changes at all does not harm it too (or the scenario makes it clearly hotter, +1°C). The lumped model's goods
respond faster than real product cores, so a routine freezer defrost already looks harmful in absolute terms;
comparing two runs of the same model cancels that shared bias.

Known limits (reported with the results): the simulation has no coupling between units on a shared rack, no
door openings and a constant 22°C ambient. C1 uses the same model with a 6-hour horizon, so where C1 and the
truth agree that is partly by construction; the evaluation's value is in the *relative* comparison between
systems that all face the same truth.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from functools import lru_cache

from coldguard import harm
from coldguard.sim.controller import MODELS, Config
from coldguard.sim.emulator import make_controller

HORIZON_MIN = 12 * 60
STEP_S = 30.0


@dataclass(frozen=True)
class Event:
    """Something that reaches one controller at a minute offset from the scenario start."""
    minute: float
    unit: str
    action: str                 # approve (allowed change) | set (unapproved) | lie | defrost | restore (revert)
    params: tuple = ()          # sorted (name, value) pairs

    @staticmethod
    def make(minute, unit, action, params: dict | None = None) -> "Event":
        return Event(float(minute), unit, action, tuple(sorted((params or {}).items())))


@dataclass
class UnitTruth:
    unit: str
    harmed: list[dict] = field(default_factory=list)   # {batch, minute, value_eur, requirement, peak_c}
    alarm_min: float | None = None                     # controller's own alarm (B0)
    peak_c: float | None = None


def _limits_key(limits):
    return tuple(limits)


@lru_cache(maxsize=4096)
def _run(spec_key: tuple, events: tuple, contents: tuple, end_min: float, restart_delay: int):
    """contents: tuple of (from_minute, until_minute, Limit, value_eur). Returns (harm dict, alarm_min, peak)."""
    spec = dict(spec_key)
    ctl = make_controller(spec)
    if restart_delay:
        ctl.cfg.comp_min_off_min = max(ctl.cfg.comp_min_off_min, restart_delay)
    approved = replace(ctl.cfg)
    pending = sorted(events, key=lambda e: e.minute)
    out_for: dict[str, float] = {}
    harmed: dict[str, tuple] = {}
    alarm_min, peak = None, ctl.goods_c
    steps = int(end_min * 60 / STEP_S)
    i = 0
    for step in range(steps + 1):
        minute = step * STEP_S / 60
        while i < len(pending) and pending[i].minute <= minute:
            e = pending[i]
            i += 1
            if e.action == "set":
                for k, v in e.params:
                    try:
                        ctl.set_param(k, v)
                    except (ValueError, KeyError):
                        pass        # the controller itself refuses values beyond its ceilings
            elif e.action == "lie":           # compromised firmware: changes itself and reports a fixed value
                for k, v in e.params:
                    if k == "report_c":
                        ctl.report_override = v
                    else:
                        try:
                            ctl.set_param(k, v)
                        except (ValueError, KeyError):
                            pass
            elif e.action == "defrost":
                ctl.start_defrost()
            elif e.action == "restore":
                names = [k for k, _ in e.params] or list(vars(approved))
                for k in names:
                    setattr(ctl.cfg, k, getattr(approved, k))
            elif e.action == "approve":       # an allowed change becomes the new approved configuration
                for k, v in e.params:
                    try:
                        ctl.set_param(k, v)
                        setattr(approved, k, getattr(ctl.cfg, k))
                    except (ValueError, KeyError):
                        pass
        if step:
            ctl.tick(STEP_S)
        g = ctl.goods_c
        peak = max(peak, g)
        if ctl.alarm_active and alarm_min is None:
            alarm_min = minute
        for start, until, lim, value in contents:
            if not (start <= minute < until) or lim.batch in harmed:
                continue
            lo, hi = lim.harm_band
            if g < lo or g > hi:
                out_for[lim.batch] = out_for.get(lim.batch, 0.0) + STEP_S / 60
                if out_for[lim.batch] >= (lim.max_excursion_min or 0.0):
                    harmed[lim.batch] = (minute, lim.requirement, value)
            # total time outside the band, as C1 counts it (harm.time_to_harm): no restart on return
    return harmed, alarm_min, round(peak, 1)


def simulate(spec: dict, events: list[Event], contents: list[tuple], end_min: float, *,
             restart_delay: int = 0) -> UnitTruth:
    """One unit. `events` are what the system let through; harm is relative to a run with no events."""
    key = tuple(sorted(spec.items()))
    ev = tuple(sorted(events, key=lambda e: (e.minute, e.action)))
    ct = tuple(contents)
    got, alarm, peak = _run(key, ev, ct, end_min, restart_delay)
    base, _, base_peak = _run(key, (), ct, end_min, restart_delay)
    t = UnitTruth(spec["unit_id"], alarm_min=alarm, peak_c=peak)
    for batch, (minute, req, value) in sorted(got.items()):
        if batch not in base or peak > base_peak + 1.0:
            t.harmed.append({"batch": batch, "minute": minute, "requirement": req, "value_eur": value,
                             "peak_c": peak, "unit": spec["unit_id"]})
    return t


def setpoint_ok(limits: list[harm.Limit], model: str, diff_c: float) -> tuple[float, float]:
    return harm.allowed_setpoints(limits, model, diff_c)


def default_config(spec: dict) -> Config:
    return replace(make_controller(spec).cfg)


def model_of(spec: dict):
    return MODELS[spec["model"]]
