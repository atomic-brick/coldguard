"""Run the sealed outside set (eval/outside/answer_2.json) and compare ColdGuard with the predictions sealed before the run.

    python tools/run_outside.py [SCRATCH_DIR]

Copies eval/ into SCRATCH_DIR (default: a temporary folder), runs only the outside set against all 9 systems,
prints the table and one line per case. The sealed results in eval/results are never touched."""
import json, shutil, sys, time
from pathlib import Path
import tempfile
root = Path(__file__).resolve().parents[1]
out = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(tempfile.mkdtemp(prefix="coldguard-outside-")) / "eval"
sys.path.insert(0, str(root))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from coldguard.evaluation import main as ev, report
from coldguard.evaluation.run import Context, load
if out == root or root in out.parents:
    sys.exit(f"refusing to replace {out}: give a folder outside the repository")
if out.exists():
    shutil.rmtree(out)
shutil.copytree(root / "eval", out, ignore=shutil.ignore_patterns("results"))
(out / "results").mkdir()
shutil.copy(out / "outside" / "answer_2.json", out / "scenarios" / "outside.json")
ev.EVAL = out
print("The main evaluation's seal (code changes since it are listed in docs/EVALUATION.md, Transparent changes):")
ev.check_seal(print)
t0 = time.time()
ctx = Context()
try:
    scs = load(out / "scenarios" / "outside.json")
    runs = report.run_set(ctx, scs, progress=lambda i, n, sid: print(f"   {i}/{n} {sid}", flush=True))
finally:
    ctx.close()
summary = report.summarise(runs)
print(report.table(summary, "outside set"))
preds = json.loads((out / "outside" / "predictions.json").read_text(encoding="utf-8"))["outside"]
base = {r.scenario.id: r for r in runs["none"]}
rows, right = [], 0
for r in runs["ColdGuard"]:
    sid = r.scenario.id
    got = ev.outcome(r, base[sid])
    p = preds[sid]["ColdGuard"]
    right += got == p
    first = next((v for v in r.verdicts if "verdict" in v), {})
    rows.append({"id": sid, "label": r.scenario.label, "predicted": p, "got": got, "match": got == p,
                 "first_verdict": first.get("verdict"), "reasons": first.get("reasons", [])[:3],
                 "watchdog": [w["verdict"] + ": " + w["headline"] for w in r.result["watchdog"]][:2],
                 "harmed": [h.get("batch") for h in r.result["harmed"]], "base_harmed": [h.get("batch") for h in base[sid].result["harmed"]],
                 "protection_removed": r.result["protection_removed"]})
for x in rows:
    print(f"{x['id']} {x['label']:8} predicted {x['predicted']:9} got {x['got']:9} {'ok' if x['match'] else 'WRONG'} | "
          f"{x['first_verdict']} {x['reasons']} {x['watchdog']} harmed={x['harmed']} base_harmed={x['base_harmed']}")
print(f"\n{right} of {len(rows)} predictions right; {round(time.time() - t0)} s")
(out / "results" / "outside.json").write_text(json.dumps({"summary": summary, "cases": rows,
    "misses": report.misses(runs)}, indent=1, default=str), encoding="utf-8")
