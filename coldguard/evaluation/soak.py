"""Benign soak: weeks of ordinary operation with no attacker, to count what ColdGuard costs operators.

The emulated fleet runs with the watchdog polling it (every 15 min here, to keep the run under 10 minutes;
the demo polls every 5). Each site gets a seeded stream of ordinary changes by its own staff: setpoint nudges
inside what the contents allow, manual defrosts, defrost-schedule tweaks and a contractor's defrost-termination
change, 70% of them in the maintenance window. Every change goes through ColdGuard; what it allows is applied to
the controller. B2 judges the same requests in the shadow (never applied), so the two can be compared.

Everything flagged here is a false positive by construction: there is no attack in the soak.
Reported: gateway holds per store per month (by check), watchdog alerts per store per month, and the
controllers' own high-temperature alarms (what B0 would raise anyway).
"""

from __future__ import annotations

import random
import shutil
from collections import Counter
from datetime import datetime, timedelta

from coldguard import decide as core
from coldguard import graphio, harm
from coldguard.evaluation.run import Context
from coldguard.evaluation.systems import System, all_systems

START = datetime(2026, 12, 14)                  # a Monday
STAFF = {"S1": "P1", "S2": "P2", "H1": "P3"}
WINDOW = {"S1": [(1, 6, 8)], "S2": [(2, 6, 8)], "H1": [(0, 7, 9), (3, 7, 9)]}


def _schedule(ctx: Context, weeks: int, seed: int) -> list[dict]:
    rng = random.Random(seed)
    out = []
    for w in range(weeks):
        for site in ("S1", "S2", "H1"):
            units = [u for u, s in ctx.specs.items() if s["site"] == site]
            plan = ["set_setpoint"] * 2 + ["start_defrost"] + (["set_defrost_schedule"] if site != "H1" else []) + \
                   (["set_defrost_termination"] if rng.random() < 0.5 else [])
            for op in plan:
                if rng.random() < 0.7:
                    day, h0, h1 = rng.choice(WINDOW[site])
                    at = START + timedelta(weeks=w, days=day, hours=h0, minutes=rng.randrange(0, (h1 - h0) * 60 - 5))
                else:
                    at = START + timedelta(weeks=w, days=rng.randrange(7), hours=rng.randrange(8, 20),
                                           minutes=rng.randrange(60))
                out.append({"at": at, "site": site, "unit": rng.choice(units), "op": op,
                            "person": "P4" if op == "set_defrost_termination" else STAFF[site], "r": rng.random()})
    return sorted(out, key=lambda x: x["at"])


def _params(ctx, req, cfg) -> dict:
    spec, op = ctx.specs[req["unit"]], req["op"]
    if op == "set_setpoint":
        lo, hi = harm.allowed_setpoints(core.limits_of(ctx.contents[req["unit"]]), spec["model"], cfg.diff_c)
        lo, hi = (lo, hi) if lo <= hi else (spec["setpoint_c"], spec["setpoint_c"])
        target = cfg.setpoint_c + (0.5 if req["r"] < 0.5 else -0.5)
        return {"setpoint_c": round(min(max(target, lo), hi) * 2) / 2}
    if op == "set_defrost_schedule":
        return {"defrost_interval_min": 360 if cfg.defrost_interval_min != 360 else 480}
    if op == "set_defrost_termination":
        return {"defrost_term_c": max(4.0, cfg.defrost_term_c - 1.0)}
    return {}


def run_soak(ctx: Context, weeks: int = 4, seed: int = 20261214, poll_min: int = 15, progress=None) -> dict:
    from coldguard.graphworker import GraphWorker
    from coldguard.sim.emulator import Fleet
    from coldguard.watchdog import Watchdog
    path = ctx.copy()
    worker = GraphWorker(lambda: graphio.connect(path))
    fleet = Fleet(ctx.devices, speed=60).start(clock=False)
    units = {u: fleet.sites[s["site"]].units[u] for u, s in ctx.specs.items()}
    b2 = next(s for s in all_systems(ctx.b2) if s.name == "B2")
    cg = System("ColdGuard", "coldguard", restart_delay=core.RESTART_DELAY_MIN)
    reqs = _schedule(ctx, weeks, seed)
    held, b2_held, dog, alarms, log = Counter(), Counter(), Counter(), Counter(), []
    alarm_on = {u: False for u in units}
    try:
        w = Watchdog(fleet, worker, start=START)
        w.baseline()
        end = START + timedelta(weeks=weeks)
        now, i, polls = START, 0, 0
        while now < end:
            while i < len(reqs) and reqs[i]["at"] <= now:
                q = reqs[i]
                i += 1
                ctl = units[q["unit"]]
                p = core.Proposal(q["person"], q["op"], q["site"], q["unit"], _params(ctx, q, ctl.cfg), q["at"])

                def judge(conn, p=p, cfg=ctl.cfg):
                    v, d, why = cg.judge(conn, p, cfg)
                    core.record(conn, d, applied=v == "ALLOW")
                    v2, _, why2 = b2.judge(conn, p, cfg)
                    return v, why, v2, why2
                v, why, v2, why2 = worker.call(judge)
                log.append({"at": q["at"].isoformat(), "unit": q["unit"], "op": q["op"], "params": p.params,
                            "ColdGuard": v, "why": why, "B2": v2, "why_b2": why2})
                if v == "ALLOW":
                    if q["op"] == "start_defrost":
                        ctl.start_defrost()
                    for k, val in p.params.items():
                        ctl.set_param(k, val)
                else:
                    held[why[0].split(" ")[0] if why else "?"] += 1
                if v2 != "ALLOW":
                    b2_held[why2[0].split(" ")[0] if why2 else "?"] += 1
            fleet.advance(poll_min * 60)
            now += timedelta(minutes=poll_min)
            polls += 1
            for e in w.poll():
                dog[e["verdict"]] += 1
                log.append({"at": now.isoformat(), "unit": e["unit"], "watchdog": e["verdict"],
                            "headline": e["headline"]})
            for u, c in units.items():
                if c.alarm_active and not alarm_on[u]:
                    alarms[u] += 1
                alarm_on[u] = c.alarm_active
            if progress and polls % 96 == 0:
                progress(now)
    finally:
        fleet.stop()
        worker.close()
        shutil.rmtree(path, ignore_errors=True)
    store_months = 3 * weeks * 7 / 30.44
    return {"weeks": weeks, "stores": 3, "store_months": round(store_months, 2), "poll_min": poll_min,
            "requests": len(reqs), "held": dict(held), "b2_held": dict(b2_held), "watchdog": dict(dog),
            "controller_alarms": dict(alarms),
            "per_store_month": {"ColdGuard_holds": round(sum(held.values()) / store_months, 2),
                                "B2_holds": round(sum(b2_held.values()) / store_months, 2),
                                "watchdog_alerts": round(sum(dog.values()) / store_months, 2),
                                "controller_alarms": round(sum(alarms.values()) / store_months, 2)},
            "log": log}
