"""ColdGuard's idea on a water plant: the same dosing-pump change is safe or harmful depending on the graph.

    python examples/water/water.py

In refrigeration, what makes a setpoint safe is what's inside the unit. Here it is the water: a chlorine pump
rate (L/h) becomes a concentration only through the flow it doses into, which changes by time of day, and the
limits come from the rules for that water. A conventional guard checks the pump's own range (0..10 L/h) and
passes every request below. The graph-aware check computes the residual chlorine each rate would give at that
hour, compares it with both limits, and cites the path to the people who drink the water.

The 2023 attacks on water utilities used default or missing passwords on internet-facing controllers
(CISA AA23-335A); in 2026, PLC logic changes in one case disabled shutdown and alarm logic (CISA AA26-097A).
Numbers here are illustrative, not engineering guidance. 40 CFR 141.65's MRDL is assessed as a running annual
average for compliance; we use it, conservatively, as a ceiling on any single change.
"""

from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from coldguard import graphio  # noqa: E402

Q_DOSE = """
MATCH (p:DosingPump {id: $pump})-[:DOSES]->(m:Main)-[:HAS_FLOW]->(f:FlowPeriod)
WHERE f.start <= $hhmm AND $hhmm < f.end
MATCH (m)-[:REQUIRES]->(q:Requirement)
WITH p, m, f, collect(q {.*}) AS reqs
MATCH path = (p)-[:DOSES]->(m)-[:FEEDS]->(:Zone)-[:SERVES]->(c:Consumer)
WITH p, m, f, reqs, path, c ORDER BY CASE c.kind WHEN 'hospital' THEN 0 WHEN 'school' THEN 1 ELSE 2 END
RETURN p.strength_mg_l AS strength, p.max_rate_l_h AS max_rate, m.demand_mg_l AS demand, f.id AS period,
       f.l_s AS flow_l_s, reqs, collect([n IN nodes(path) | coalesce(n.name, n.id)]) AS paths
"""

SCENARIOS = [
    ("operator", "14:00", 4.0, "daytime increase after a main flush"),
    ("operator", "02:00", 4.0, "the same rate, at night"),
    ("attacker", "14:00", 10.0, "pump to its maximum: an overdose"),
    ("attacker", "14:00", 0.0, "disinfection off"),
]


def residual(rate_l_h: float, strength: float, flow_l_s: float, demand: float) -> float:
    return max(0.0, rate_l_h * strength / (flow_l_s * 3600) - demand)


def judge(conn, pump: str, hhmm: str, rate: float) -> dict:
    r = conn.execute(Q_DOSE, {"pump": pump, "hhmm": hhmm}).fetchall()[0]
    res = residual(rate, r["strength"], r["flow_l_s"], r["demand"])
    hi = next(q for q in r["reqs"] if q.get("max_mg_l") is not None)
    lo = next(q for q in r["reqs"] if q.get("min_mg_l") is not None)
    per_mg = r["strength"] / (r["flow_l_s"] * 3600)              # mg/L added per L/h
    allowed = ((lo["min_mg_l"] + r["demand"]) / per_mg, (hi["max_mg_l"] + r["demand"]) / per_mg)
    if res > hi["max_mg_l"]:
        verdict, why = "BLOCK", f"residual {res:.2f} mg/L is above {hi['id']} {hi['max_mg_l']:g} mg/L ({hi['source']})"
    elif res < lo["min_mg_l"]:
        verdict, why = "BLOCK", (f"residual {res:.2f} mg/L is below {lo['id']} {lo['min_mg_l']:g} mg/L "
                                 f"({lo['source']}; the rule's {lo['allowance_h']} h allowance is not spent on "
                                 "a deliberate change)")
    else:
        verdict, why = "ALLOW", f"residual {res:.2f} mg/L is within {lo['min_mg_l']:g}..{hi['max_mg_l']:g} mg/L"
    return {"verdict": verdict, "why": why, "residual": round(res, 2), "period": r["period"],
            "flow_l_s": r["flow_l_s"], "allowed": [round(a, 2) for a in allowed], "paths": r["paths"],
            "fixed_range": "ALLOW" if 0 <= rate <= r["max_rate"] else "BLOCK"}


def main(out=print) -> list[dict]:
    tmp = Path(tempfile.mkdtemp(prefix="cg-water-"))
    try:
        conn = graphio.connect(tmp / "water")
        graphio.run_script(conn, (Path(__file__).parent / "water_seed.cypher").read_text(encoding="utf-8"))
        out("Water plant WTP-1, chlorine pump CL-1 (sodium hypochlorite into main M-1)")
        results = []
        for who, hhmm, rate, what in SCENARIOS:
            d = judge(conn, "CL-1", hhmm, rate)
            results.append({"who": who, "at": hhmm, "rate_l_h": rate, **d})
            out(f"\n  {hhmm} {who}: CL-1 -> {rate:g} L/h ({what})")
            out(f"    fixed pump range 0..10 L/h: {d['fixed_range']}")
            out(f"    graph-aware: {d['verdict']}  {d['why']}")
            out(f"    flow {d['flow_l_s']:g} L/s ({d['period']}); allowed now: {d['allowed'][0]:g}..{d['allowed'][1]:g} L/h")
            if d["verdict"] == "BLOCK":
                for p in d["paths"]:
                    out(f"    path: {' -> '.join(p)}")
        conn.close()
        return results
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main()
