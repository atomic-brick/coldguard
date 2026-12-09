"""Display-case thermal model.

The equations follow the structure of the supermarket refrigeration benchmark (Larsen, Izadi-Zamanabadi &
Wisniewski, ECC 2007). The parameter values are our own assumptions, not taken from that benchmark: round values
for a small display case, chosen so the goods respond quickly (an early, cautious estimate of harm).

Three lumped temperatures: goods, evaporator wall, air.

    M_g c_g dT_g/dt = -UA_ga (T_g - T_a)
    M_w c_w dT_w/dt =  UA_aw (T_a - T_w) - Q_e + Q_h
    M_a c_a dT_a/dt =  UA_ga (T_g - T_a) + Q_load - UA_aw (T_a - T_w)

Documented changes to the published benchmark (it has no ambient term and heats without limit):
  1. Q_load = UA_amb (T_amb - T_air)  instead of a constant 3000 W.
  2. Q_h = defrost heater power on the wall while the heater is on.
  3. Evaporator: Q_e = UA_wr (T_w - T_evap) while cooling, with a fixed evaporating temperature, instead of
     the refrigerant-mass dynamics.

Limitations (stated in the README): lumped goods respond in minutes, faster than a real product core. Only the
`blood_fridge` preset is checked against measurements (NIST, tools/validate_thermal.py); the supermarket presets
are our assumptions and are not validated.
"""

from __future__ import annotations

from dataclasses import dataclass, replace


@dataclass(frozen=True)
class CaseParams:
    kind: str
    m_goods: float        # kg
    cp_goods: float       # J/(kg K)
    ua_goods_air: float   # W/K
    m_wall: float         # kg
    cp_wall: float        # J/(kg K)
    ua_air_wall: float    # W/K
    m_air: float          # kg
    cp_air: float         # J/(kg K)
    ua_wall_ref: float    # W/K, evaporator while cooling
    t_evap: float         # °C, evaporating temperature
    ua_amb: float         # W/K, ambient coupling (change 1)
    heater_w: float       # W, defrost heater (change 2)
    source: str


# Chilled display case. Our own assumed values (not validated): 150 kg of goods as a light lumped mass that
# responds quickly, a 200 kg steel coil and pan (500 J/kg K), 40 kg of air (1000 J/kg K), ambient coupling
# 150 W/K (about 2.8 kW of load at 22°C room, 3.5°C air), a 3.5 kW defrost heater.
CHILLER = CaseParams(
    kind="chiller", m_goods=150, cp_goods=1000, ua_goods_air=250, m_wall=200, cp_wall=500,
    ua_air_wall=450, m_air=40, cp_air=1000, ua_wall_ref=450, t_evap=-10.0, ua_amb=150,
    heater_w=3500, source="our assumed values for a small chilled display case (not validated)",
)

# Frozen variant of the same case: our assumed values (frozen goods, colder evaporator, better insulation).
FREEZER = replace(
    CHILLER, kind="freezer", cp_goods=1800, ua_amb=60, t_evap=-32.0, heater_w=4000,
    source="our assumed values for a frozen display case (not validated)",
)
# Medical presets: our own values throughout; the wall's and air's heat capacities are textbook constants for
# copper (385 J/kg K) and air (about 1000 J/kg K). blood_fridge is checked against NIST IR 7900 (VALIDATION.md).
BLOOD_FRIDGE = CaseParams(
    kind="blood_fridge", m_goods=60, cp_goods=3500, ua_goods_air=80, m_wall=80, cp_wall=385, ua_air_wall=150,
    m_air=15, cp_air=1000, ua_wall_ref=150, t_evap=-6.0, ua_amb=20, heater_w=800,
    source="illustrative small medical fridge",
)
PLASMA_FREEZER = CaseParams(
    kind="plasma_freezer", m_goods=50, cp_goods=1800, ua_goods_air=60, m_wall=80, cp_wall=385, ua_air_wall=120,
    m_air=10, cp_air=1000, ua_wall_ref=150, t_evap=-42.0, ua_amb=12, heater_w=800,
    source="illustrative small plasma freezer",
)

PRESETS = {p.kind: p for p in (CHILLER, FREEZER, BLOOD_FRIDGE, PLASMA_FREEZER)}


@dataclass
class CaseState:
    t_goods: float
    t_wall: float
    t_air: float


def step(p: CaseParams, s: CaseState, dt: float, *, cooling: bool, heater: bool, t_amb: float) -> CaseState:
    """Advance the case by dt seconds (explicit Euler, sub-stepped for stability)."""
    n = max(1, int(dt // 2.0) + (1 if dt % 2.0 else 0))
    h = dt / n
    g, w, a = s.t_goods, s.t_wall, s.t_air
    for _ in range(n):
        q_e = p.ua_wall_ref * (w - p.t_evap) if cooling and w > p.t_evap else 0.0
        q_h = p.heater_w if heater else 0.0
        q_load = p.ua_amb * (t_amb - a)
        dg = -p.ua_goods_air * (g - a) / (p.m_goods * p.cp_goods)
        dw = (p.ua_air_wall * (a - w) - q_e + q_h) / (p.m_wall * p.cp_wall)
        da = (p.ua_goods_air * (g - a) + q_load - p.ua_air_wall * (a - w)) / (p.m_air * p.cp_air)
        g, w, a = g + h * dg, w + h * dw, a + h * da
    return CaseState(g, w, a)


def steady_state(p: CaseParams, setpoint: float) -> CaseState:
    """A plausible starting state near the setpoint."""
    return CaseState(t_goods=setpoint + 0.5, t_wall=setpoint - 4.0, t_air=setpoint + 0.5)
