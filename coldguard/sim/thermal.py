"""Display-case thermal model.

Derived from the supermarket refrigeration benchmark (Larsen, Izadi-Zamanabadi & Wisniewski, ECC 2007),
with parameters from the mintOC reprint of the 2007 HYCON report and equations checked against the
IFAC 2008 reprints (Sarabia & de Prada; Sonntag et al.). Sources: docs/research/notes/cold_chain_physics.md.

Three lumped temperatures: goods, evaporator wall, air.

    M_g c_g dT_g/dt = -UA_ga (T_g - T_a)
    M_w c_w dT_w/dt =  UA_aw (T_a - T_w) - Q_e + Q_h
    M_a c_a dT_a/dt =  UA_ga (T_g - T_a) + Q_load - UA_aw (T_a - T_w)

Documented changes to the published benchmark (it has no ambient term and heats without limit):
  1. Q_load = UA_amb (T_amb - T_air)  instead of a constant 3000 W.
  2. Q_h = defrost heater power on the wall while the heater is on.
  3. Evaporator: Q_e = UA_wr (T_w - T_evap) while cooling, with UA_wr = 500 W/K (the "simplified" variant
     in Leth et al. 2015) and a fixed evaporating temperature, instead of the refrigerant-mass dynamics.

Limitations (stated in the README): lumped goods respond in minutes, faster than a real product core, so
time-to-harm estimates are early (conservative). Presets other than `chiller` are illustrative.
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


# Benchmark display case (chilled). Mass and UA values: mintOC / Larsen et al. 2007.
# UA_amb = 162 W/K makes the nominal load 3000 W at 22°C room / 3.5°C air, matching the benchmark's
# daytime Q_airload. Heater 4 kW gives a ~47°C plateau at 22°C room (~50°C at 25°C).
CHILLER = CaseParams(
    kind="chiller", m_goods=200, cp_goods=1000, ua_goods_air=300, m_wall=260, cp_wall=385,
    ua_air_wall=500, m_air=50, cp_air=1000, ua_wall_ref=500, t_evap=-10.0, ua_amb=162,
    heater_w=4000, source="Larsen et al. 2007 benchmark (mintOC params) + ambient and heater terms",
)

# Illustrative variants (same structure, plausible values; labelled illustrative everywhere).
FREEZER = replace(
    CHILLER, kind="freezer", cp_goods=1800, ua_amb=60, t_evap=-32.0, heater_w=4000,
    source="illustrative variant of the benchmark (frozen goods)",
)
BLOOD_FRIDGE = replace(
    CHILLER, kind="blood_fridge", m_goods=60, cp_goods=3500, ua_goods_air=80, m_wall=80, ua_air_wall=150,
    m_air=15, ua_wall_ref=150, t_evap=-6.0, ua_amb=20, heater_w=800,
    source="illustrative small medical fridge",
)
PLASMA_FREEZER = replace(
    CHILLER, kind="plasma_freezer", m_goods=50, cp_goods=1800, ua_goods_air=60, m_wall=80, ua_air_wall=120,
    m_air=10, ua_wall_ref=150, t_evap=-42.0, ua_amb=12, heater_w=800,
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
