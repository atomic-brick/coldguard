"""Run a sealed outside set and compare the results with the predictions sealed before the run.

    python tools/run_outside.py [--set outside|outside2|outside3] [SCRATCH_DIR]

outside   (default) eval/outside/answer_2.json: 20 cases by GPT-6, Dec 10
outside2  eval/outside2/answer_1.json: 20 rack and spread cases by GPT-6, Dec 10
outside3  eval/outside3/answer_1.json: 20 rack and spread cases by Gemini 4 Neon, same brief as outside2, Dec 10

Copies eval/ into SCRATCH_DIR (default: a temporary folder), runs only that set against all 9 systems,
prints the table and one line per case. The sealed results in eval/results are never touched."""
import json, shutil, sys, time
from pathlib import Path
import tempfile
root = Path(__file__).resolve().parents[1]
SETS = {"outside": "answer_2.json", "outside2": "answer_1.json", "outside3": "answer_1.json"}
args = sys.argv[1:]
name = "outside"
if args[:1] == ["--set"]:
    if len(args) < 2 or args[1] not in SETS:
        sys.exit(f"--set takes one of: {', '.join(SETS)}")
    name, args = args[1], args[2:]
out = Path(args[0]).resolve() if args else Path(tempfile.mkdtemp(prefix=f"coldguard-{name}-")) / "eval"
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
shutil.copy(out / name / SETS[name], out / "scenarios" / f"{name}.json")
ev.EVAL = out
print("The main evaluation's seal (code changes since it are listed in docs/EVALUATION.md, Transparent changes):")
ev.check_seal(print)
t0 = time.time()
ctx = Context()
try:
    scs = load(out / "scenarios" / f"{name}.json")
    runs = report.run_set(ctx, scs, progress=lambda i, n, sid: print(f"   {i}/{n} {sid}", flush=True))
finally:
    ctx.close()
summary = report.summarise(runs)
print(report.table(summary, f"{name} set"))
preds = json.loads((out / name / "predictions.json").read_text(encoding="utf-8"))[name]
base = {r.scenario.id: r for r in runs["none"]}
# every system the predictions name (the first set predicted ColdGuard only)
systems = [s for s in runs if any(s in p for p in preds.values())]
rows, right = [], {s: 0 for s in systems}
for i, r in enumerate(runs["ColdGuard"]):
    sid = r.scenario.id
    got = {s: ev.outcome(runs[s][i], base[sid]) for s in systems}
    for s in systems:
        right[s] += got[s] == preds[sid][s]
    p = preds[sid]["ColdGuard"]
    first = next((v for v in r.verdicts if "verdict" in v), {})
    row = {"id": sid, "label": r.scenario.label, "predicted": p, "got": got["ColdGuard"], "match": got["ColdGuard"] == p,
           "first_verdict": first.get("verdict"), "reasons": first.get("reasons", [])[:3],
           "watchdog": [w["verdict"] + ": " + w["headline"] for w in r.result["watchdog"]][:2],
           "harmed": [h.get("batch") for h in r.result["harmed"]], "base_harmed": [h.get("batch") for h in base[sid].result["harmed"]],
           "protection_removed": r.result["protection_removed"]}
    if len(systems) > 1:
        row["verdicts"] = [v.get("verdict") for v in r.verdicts]
        row["others"] = {s: {"predicted": preds[sid][s], "got": got[s]} for s in systems if s != "ColdGuard"}
    rows.append(row)
for x in rows:
    others = "".join(f" | {s} {o['got']}{'' if o['got'] == o['predicted'] else ' (predicted ' + o['predicted'] + ')'}"
                     for s, o in x.get("others", {}).items())
    print(f"{x['id']} {x['label']:8} predicted {x['predicted']:9} got {x['got']:9} {'ok' if x['match'] else 'WRONG'} | "
          f"{x.get('verdicts', x['first_verdict'])} {x['reasons']} {x['watchdog']} harmed={x['harmed']} "
          f"base_harmed={x['base_harmed']}{others}")
print("\n" + "; ".join(f"{s}: {right[s]} of {len(rows)} predictions right" for s in systems)
      + f"; {round(time.time() - t0)} s")
result = {"summary": summary, "cases": rows, "misses": report.misses(runs)}
if len(systems) > 1:
    result["predictions_right"] = right
(out / "results" / f"{name}.json").write_text(json.dumps(result, indent=1, default=str), encoding="utf-8")
