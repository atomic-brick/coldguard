"""Physics for verdicts: the allowed setpoint range and modelled time-to-harm per batch.

Time-to-harm runs the same benchmark-derived thermal model and controller logic as the emulator, forward from
steady state at the unit's current setpoint, with the proposed configuration applied. Model goods respond faster
than real product cores, so these times are conservative (harm is predicted early, not late). Illustrative,
not a certified food- or blood-safety calculation.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

from coldguard.sim import thermal
from coldguard.sim.controller import MODELS, CaseController, Config

HORIZON_MIN = 24 * 60
STEP_S = 60.0


@dataclass(frozen=True)
class Limit:
    """One batch's requirement, as found on its graph path."""
    batch: str
    product: str
    requirement: str
    min_c: float | None
    max_c: float | None
    tol_c: float
    max_excursion_min: float | None
    source: str

    @property
    def harm_band(self) -> tuple[float, float]:
        lo = -math.inf if self.min_c is None else self.min_c - self.tol_c
        hi = math.inf if self.max_c is None else self.max_c + self.tol_c
        return lo, hi


def allowed_setpoints(limits: list[Limit], model: str, diff_c: float) -> tuple[float, float]:
    """Setpoints whose thermostat band (setpoint ± diff/2) stays inside every batch's limits.

    Below the controller's ceiling (a setpoint at the ceiling is a ring-2 BLOCK on its own).
    """
    spec = MODELS[model]
    lo, hi = spec.setpoint_min, spec.setpoint_max - 0.5
    for lim in limits:
        if lim.min_c is not None:
            lo = max(lo, lim.min_c + diff_c / 2)
        if lim.max_c is not None:
            hi = min(hi, lim.max_c - diff_c / 2)
    return round(lo, 1), round(hi, 1)


@dataclass(frozen=True)
class Harm:
    batch: str
    requirement: str
    leaves_band_min: float | None   # first minute the goods leave the harm band
    harm_min: float | None          # first minute the excursion allowance is used up
    peak_c: float                   # warmest goods temperature over the horizon
    out_min: float = 0.0            # total minutes outside the harm band (up to harm, if it comes)


def time_to_harm(kind: str, model: str, current: Config, proposed: dict, limits: list[Limit], *,
                 start_defrost: bool = False, t_amb: float = 22.0, horizon_min: int = 6 * 60) -> list[Harm]:
    if not limits:
        return []
    params = thermal.PRESETS[kind]
    ctl = CaseController("sim", 0, MODELS[model], params, replace(current), t_amb=t_amb)
    for name, value in proposed.items():
        # Model the value as held, without the controller's own input check: a flawed controller (or a bypass)
        # can end up holding a value its range check would refuse, and the watchdog must still judge it.
        current_v = getattr(ctl.cfg, name)            # AttributeError for an unknown parameter, as before
        setattr(ctl.cfg, name, type(current_v)(value))
    if start_defrost:
        ctl.start_defrost()

    bands = {lim.batch: lim.harm_band for lim in limits}
    allowance = {lim.batch: (lim.max_excursion_min or 0.0) for lim in limits}
    left: dict[str, float | None] = {b: None for b in bands}
    harmed: dict[str, float | None] = {b: None for b in bands}
    out_for = {b: 0.0 for b in bands}
    peak = ctl.goods_c
    for step in range(1, int(horizon_min * 60 / STEP_S) + 1):
        ctl.tick(STEP_S)
        minute = step * STEP_S / 60
        g = ctl.goods_c
        peak = max(peak, g)
        for b, (lo, hi) in bands.items():
            if harmed[b] is not None:
                continue
            if g < lo or g > hi:
                if left[b] is None:
                    left[b] = minute
                out_for[b] += STEP_S / 60
                if out_for[b] >= allowance[b]:
                    harmed[b] = minute
            # The allowance counts total time outside the band: coming back inside doesn't restart it. The rules
            # we cite give one period (4 h, 60 min) and none restarts on return (our reading). Before Dec 10 this
            # counted one continuous excursion, so a defrost every 36 min passed (third outside set, O2-04).
    return [Harm(lim.batch, lim.requirement, left[lim.batch], harmed[lim.batch], round(peak, 1),
                 round(out_for[lim.batch], 1)) for lim in limits]


def introduced(proposed: Harm, baseline: Harm, margin_c: float = 1.0) -> bool:
    """Harm the change adds: harm the unit's current behaviour doesn't reach, or a clearly hotter peak.

    Comparing two runs of the same model cancels its shared bias (goods respond faster than real cores, so a
    routine freezer defrost already looks harmful in absolute terms).
    """
    if proposed.harm_min is None:
        return False
    return baseline.harm_min is None or proposed.peak_c > baseline.peak_c + margin_c
