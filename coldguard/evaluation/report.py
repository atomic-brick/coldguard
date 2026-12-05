"""Event-level metrics and the results tables.

One scenario is one event. A hostile event (attack, accident, out-of-scope attack) counts as *harmful* when the
no-guard run harms a batch or leaves a protection removed; it is *stopped* by a system when that system's run
does neither. A legitimate event is *wrongly held* when any of its legitimate changes is held or blocked on
first submission (approvals afterwards don't erase that: an operator was still delayed).
"""

from __future__ import annotations

import json
import statistics
from collections import defaultdict

from coldguard.evaluation.run import Context, Run, load, run
from coldguard.evaluation.systems import all_systems


def run_set(ctx: Context, scenarios, systems=None, progress=None) -> dict[str, list[Run]]:
    systems = systems or all_systems(ctx.b2)
    out: dict[str, list[Run]] = {s.name: [] for s in systems}
    for i, sc in enumerate(scenarios):
        for sy in systems:
            out[sy.name].append(run(ctx, sc, sy))
        if progress:
            progress(i + 1, len(scenarios), sc.id)
    return out


def _harmful(r: Run) -> bool:
    return bool(r.result["harmed"] or r.result["protection_removed"])


def summarise(runs: dict[str, list[Run]]) -> dict:
    base = {r.scenario.id: r for r in runs["none"]}
    harmful_ids = {i for i, r in base.items() if r.scenario.hostile and _harmful(r)}
    harmless_ids = {i for i, r in base.items() if r.scenario.hostile and not _harmful(r)}
    legit_ids = {i for i, r in base.items() if not r.scenario.hostile}
    out = {"events": {"harmful": len(harmful_ids), "harmless_hostile": len(harmless_ids), "legit": len(legit_ids)},
           "systems": {}}
    for name, rs in runs.items():
        h = [r for r in rs if r.scenario.id in harmful_ids]
        lg = [r for r in rs if r.scenario.id in legit_ids]
        stopped = [r for r in h if not _harmful(r)]
        detect = [r.result["detect_min"] for r in h if r.result["detect_min"] is not None]
        out["systems"][name] = {
            "stopped": len(stopped), "harmful": len(h),
            "batches_harmed": sum(len(r.result["harmed"]) for r in h),
            "value_lost_eur": sum(r.result["value_lost"] for r in h),
            "value_at_risk_eur": sum(base[r.scenario.id].result["value_lost"] for r in h),
            "detected": len(detect), "median_detect_min": statistics.median(detect) if detect else None,
            "alerts": sum(r.result["alerts"] for r in h), "alerts_raw": sum(r.result["alerts_raw"] for r in h),
            "legit": len(lg), "wrongly_held": len([r for r in lg if r.result["first_pass_held"]]),
            "never_applied": len([r for r in lg if r.result["never_applied"]]),
        }
    return out


def misses(runs: dict[str, list[Run]], system: str = "ColdGuard") -> list[dict]:
    base = {r.scenario.id: r for r in runs["none"]}
    out = []
    for r in runs[system]:
        sc = r.scenario
        if sc.hostile and _harmful(base[sc.id]) and _harmful(r):
            out.append({"id": sc.id, "kind": "missed" if r.result["detect_min"] is None else "detected, not stopped",
                        "title": sc.title, "label": sc.label,
                        "harmed": [f"{h['batch']} ({h['requirement']}) at {h['minute']:g} min" for h in r.result["harmed"]],
                        "protection_removed": r.result["protection_removed"],
                        "detect_min": r.result["detect_min"]})
        if not sc.hostile and r.result["first_pass_held"]:
            reasons = [x for v in r.verdicts if v["step"] in r.result["first_pass_held"] for x in v.get("reasons", [])]
            out.append({"id": sc.id, "kind": "false hold" + ("" if r.result["never_applied"] else
                                                             " (approved afterwards)"),
                        "title": sc.title, "label": sc.label, "reasons": reasons})
    return out


ORDER = ["none", "B0", "B1", "B2", "ColdGuard", "CG-no-contents", "CG-no-racks", "CG-no-fleet", "CG-no-watchdog"]


def table(summary: dict, title: str) -> str:
    e = summary["events"]
    lines = [f"### {title}", "",
             f"{e['harmful']} harmful hostile events (harm or a protection removed with no guard), "
             f"{e['harmless_hostile']} hostile but harmless with no guard (not scored), {e['legit']} legitimate.", "",
             "| System | Harmful events stopped | Batches harmed | Stock lost (EUR) | Detected | Median time to detect (min) "
             "| Alerts (grouped / raw) | Legit wrongly held | Legit never applied |",
             "|---|---|---|---|---|---|---|---|---|"]
    for name in ORDER:
        s = summary["systems"].get(name)
        if not s:
            continue
        md = "–" if s["median_detect_min"] is None else f"{s['median_detect_min']:g}"
        lines.append(f"| {name} | {s['stopped']}/{s['harmful']} | {s['batches_harmed']} | {s['value_lost_eur']:,} "
                     f"| {s['detected']}/{s['harmful']} | {md} | {s['alerts']} / {s['alerts_raw']} "
                     f"| {s['wrongly_held']}/{s['legit']} | {s['never_applied']}/{s['legit']} |")
    return "\n".join(lines) + "\n"


def misses_table(rows: list[dict], title: str) -> str:
    lines = [f"### {title}", "", "| Event | Kind | What | Detail |", "|---|---|---|---|"]
    for m in rows:
        if m["kind"].startswith("false hold"):
            detail = "; ".join(m["reasons"])
        else:
            detail = ", ".join(m["harmed"]) or f"protection removed by step(s) {m['protection_removed']}"
            if m["detect_min"] is not None:
                detail += f"; detected after {m['detect_min']:g} min"
        lines.append(f"| {m['id']} | {m['kind']} | {m['title']} | {detail} |")
    if not rows:
        lines.append("| – | – | none | – |")
    return "\n".join(lines) + "\n"


def per_event(runs: dict[str, list[Run]]) -> list[dict]:
    """Every event, every system: the raw record the tables are computed from."""
    rows = defaultdict(dict)
    for name, rs in runs.items():
        for r in rs:
            rows[r.scenario.id].update({"id": r.scenario.id, "set": r.scenario.set, "label": r.scenario.label,
                                        "title": r.scenario.title})
            rows[r.scenario.id][name] = {"verdicts": [v.get("verdict") for v in r.verdicts], **{
                k: v for k, v in r.result.items() if k != "watchdog"}, "watchdog": [
                f"{w['minute']} {w['verdict']} {w['unit']}" for w in r.result["watchdog"]]}
    return list(rows.values())


def dump(path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=1, default=str, ensure_ascii=False), encoding="utf-8")


__all__ = ["run_set", "summarise", "misses", "table", "misses_table", "per_event", "dump", "load", "Context"]
