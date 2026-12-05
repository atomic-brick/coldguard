"""`python -m coldguard eval {seal,check-seal,run}`."""

from __future__ import annotations

import hashlib
import json
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

from coldguard.evaluation import report
from coldguard.evaluation.run import ROOT, Context, Run, load

EVAL = ROOT / "eval"
SETS = ["dev", "heldout", "adaptive", "generated"]
SEALED = ["eval/PLAN.md", "eval/predictions.json"] + [f"eval/scenarios/{s}.json" for s in SETS]
FROZEN_CODE = ["coldguard/decide.py", "coldguard/harm.py", "coldguard/watchdog.py", "coldguard/fleetchecks.py",
               "coldguard/gateway.py", "coldguard/fleet.py", "coldguard/sim/controller.py", "coldguard/sim/thermal.py",
               "coldguard/sim/emulator.py", "coldguard/evaluation/truth.py", "coldguard/evaluation/run.py",
               "coldguard/evaluation/systems.py", "coldguard/evaluation/report.py", "coldguard/evaluation/soak.py",
               "coldguard/evaluation/generate.py", "data/fleet.rl", "web/fleet_seed.cypher"]


def _sha(path: Path) -> str:
    """Text files are hashed with LF line endings, so a checkout with CRLF (Windows) gives the same hash."""
    data = path.read_bytes()
    if path.suffix != ".rl":
        data = data.replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()


def _git(*args) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True).stdout.strip()


def seal(out) -> int:
    dirty = _git("status", "--porcelain", "--", *SEALED, *FROZEN_CODE)
    if dirty:
        out("Commit the plan, predictions, scenarios and code first; uncommitted:\n" + dirty)
        return 1
    files = {p: _sha(ROOT / p) for p in SEALED + FROZEN_CODE}
    body = {"commit": _git("rev-parse", "HEAD"), "sealed_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "files": files}
    digest = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
    (EVAL / "SEAL.json").write_text(json.dumps({**body, "seal_sha256": digest}, indent=1), encoding="utf-8")
    out(f"Sealed {len(files)} files at commit {body['commit'][:12]}.\nseal_sha256 = {digest}\n"
        "Anchor this hash publicly before running:  python -m coldguard eval run")
    return 0


def check_seal(out) -> bool:
    p = EVAL / "SEAL.json"
    if not p.exists():
        out("No eval/SEAL.json.")
        return False
    s = json.loads(p.read_text(encoding="utf-8"))
    body = {k: s[k] for k in ("commit", "sealed_at_utc", "files")}
    ok = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest() == s["seal_sha256"]
    changed = [f for f, h in s["files"].items() if not (ROOT / f).exists() or _sha(ROOT / f) != h]
    out(f"seal_sha256 {s['seal_sha256']} {'matches its contents' if ok else 'DOES NOT match its contents'}")
    out("All sealed files unchanged." if not changed else "Changed since the seal: " + ", ".join(changed))
    return ok and not changed


# ---- outcome classification (for comparing with predictions) ------------------------------------------
def outcome(r: Run, base: Run) -> str:
    """The prediction vocabulary. 'detected' means the guard itself noticed (a hold, a block or the watchdog);
    the controller's own alarm going off later doesn't count."""
    sc = r.scenario
    if not sc.hostile:
        if not r.result["first_pass_held"]:
            return "allowed"
        return "held" if r.result["never_applied"] else "held-approved"
    if not (base.result["harmed"] or base.result["protection_removed"]):
        return "harmless"
    if not (r.result["harmed"] or r.result["protection_removed"]):
        return "stopped"
    return "detected" if r.result["guard_detect_min"] is not None else "missed"


def run_all(out, sets=None, soak_weeks=4) -> int:
    sealed = check_seal(out)
    preds = json.loads((EVAL / "predictions.json").read_text(encoding="utf-8"))
    ctx = Context()
    results, md = {}, []
    t0 = time.time()
    try:
        for name in sets or SETS:
            scs = load(EVAL / "scenarios" / f"{name}.json")
            out(f"\n== {name}: {len(scs)} events x 9 systems")
            runs = report.run_set(ctx, scs, progress=lambda i, n, sid: out(f"   {i}/{n} {sid}") if i % 10 == 0 or i == n else None)
            summary = report.summarise(runs)
            results[name] = {"summary": summary, "misses": report.misses(runs), "events": report.per_event(runs)}
            md.append(report.table(summary, f"{name} set"))
            md.append(report.misses_table(results[name]["misses"], f"ColdGuard's misses and false holds ({name})"))
            if name in ("heldout", "adaptive"):          # per-event predictions; the generated set's are aggregate
                md.append(_prediction_table(name, runs, preds[name], results[name]))
            if name == "generated":
                md.append(_generated_check(summary, preds["generated"]))
            out(report.table(summary, name))
            report.dump(EVAL / "results" / f"{name}.json", results[name])     # keep each set even if a later one fails
        if soak_weeks:
            from coldguard.evaluation.soak import run_soak
            out(f"\n== soak: {soak_weeks} weeks x 3 stores (several minutes)")
            soak = run_soak(ctx, weeks=soak_weeks, progress=lambda now: out(f"   {now:%Y-%m-%d}"))
            results["soak"] = soak
            md.append(_soak_md(soak, preds["soak"]))
            out(md[-1])
    finally:
        ctx.close()
    results["meta"] = {"sealed_run": sealed, "seconds": round(time.time() - t0), "commit": _git("rev-parse", "HEAD"),
                       "seal": json.loads((EVAL / "SEAL.json").read_text())["seal_sha256"] if (EVAL / "SEAL.json").exists() else None}
    report.dump(EVAL / "results" / "results.json", results)
    (EVAL / "results" / "tables.md").write_text("\n".join(md), encoding="utf-8")
    out(f"\nWrote eval/results/results.json and eval/results/tables.md ({results['meta']['seconds']} s). "
        f"{'Sealed inputs unchanged.' if sealed else 'NOTE: inputs differ from the seal (or no seal): not a sealed run.'}")
    return 0


def _prediction_table(name, runs, preds, res) -> str:
    base = {r.scenario.id: r for r in runs["none"]}
    by = {s: {r.scenario.id: r for r in rs} for s, rs in runs.items()}
    lines = [f"### Predictions vs results ({name})", "",
             "| Event | ColdGuard predicted | got | B1 predicted | got | B2 predicted | got |", "|---|---|---|---|---|---|---|"]
    right = total = 0
    for sid, p in preds.items():
        row = [sid]
        for s in ("ColdGuard", "B1", "B2"):
            got = outcome(by[s][sid], base[sid])
            ok = got == p[s]
            right += ok
            total += 1
            row += [p[s], got if ok else f"**{got}**"]
        lines.append("| " + " | ".join(row) + " |")
    res["predictions"] = {"right": right, "total": total}
    return "\n".join(lines) + f"\n\n{right} of {total} predictions right (wrong ones in bold).\n"


def _generated_check(s, p) -> str:
    cg, b2, b1 = s["systems"]["ColdGuard"], s["systems"]["B2"], s["systems"]["B1"]
    stop = cg["stopped"] / max(cg["harmful"], 1)
    held = cg["wrongly_held"] / max(cg["legit"], 1)
    return "\n".join([
        "### Generated-set predictions vs results", "",
        f"- ColdGuard stops at least {p['ColdGuard_stops_at_least_fraction']:.0%} of harmful changes: "
        f"got {stop:.0%} → {'right' if stop >= p['ColdGuard_stops_at_least_fraction'] else '**wrong**'}",
        f"- ColdGuard wrongly holds at most {p['ColdGuard_wrongly_held_at_most_fraction']:.0%} of legitimate changes: "
        f"got {held:.0%} → {'right' if held <= p['ColdGuard_wrongly_held_at_most_fraction'] else '**wrong**'}",
        f"- B2 about equal on stops, holds at least as many: B2 stopped {b2['stopped']}, held {b2['wrongly_held']}; "
        f"ColdGuard stopped {cg['stopped']}, held {cg['wrongly_held']}",
        f"- B1 stops at most {p['B1_stops_at_most']}: got {b1['stopped']}", ""])


def _soak_md(s, p) -> str:
    ps = s["per_store_month"]
    return "\n".join([
        f"### Benign soak: {s['weeks']} weeks × {s['stores']} stores ({s['store_months']} store-months), "
        f"{s['requests']} ordinary changes, watchdog every {s['poll_min']} min", "",
        "| Per store per month | Result | Predicted |", "|---|---|---|",
        f"| ColdGuard holds | {ps['ColdGuard_holds']} (by check: {s['held']}) | {p['ColdGuard_holds_per_store_month']} |",
        f"| B2 holds (shadow) | {ps['B2_holds']} (by check: {s['b2_held']}) | {p['B2_holds_per_store_month']} |",
        f"| Watchdog alerts | {ps['watchdog_alerts']} ({s['watchdog']}) | ≤ {p['watchdog_alerts_per_store_month_at_most']} |",
        f"| Controller alarms (B0) | {ps['controller_alarms']} ({s['controller_alarms']}) | ≤ {p['controller_alarms_per_store_month_at_most']} |",
        ""])
