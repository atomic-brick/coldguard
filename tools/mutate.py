"""Mutation tests for the decision core, from the XACML fault model (SCOPE §12; docs/MUTATION.md).

    python tools/mutate.py [--jobs 4] [--only M01 M02 ...]

Each mutant is one deliberate fault in coldguard/decide.py or coldguard/harm.py, named by the XACML mutation
operator it follows (Xu & Shrestha, SACMAT '22):
  CRE  change a rule's effect           a check's RED/AMBER becomes GREEN (or RED becomes AMBER)
  RER  remove a rule                    a check, or one MATCH path, is deleted
  RTT  rule target to true              a WHERE guard is deleted, so the rule applies to everything
  CRC  change the combining algorithm   how check outcomes combine into a verdict
  BND  boundary (classic)               < becomes <=, a limit moves
  PLM  path length                      a variable-length path pattern is shortened
Every mutant runs, in its own copy of the repository, against three independent sources of tests:
  tests  the test suite (without the OpenPLC and browser tests); killed if any test fails
  grid   the 605-case decision grid plus the demo scenes, whose verdicts an independent implementation (the
         browser's JavaScript port, tools/web_parity.mjs) reproduces; killed if any verdict or check differs
  eval   ColdGuard on the dev, held-out, adaptive and generated scenario sets; killed if any scenario's
         outcome differs from the unmutated code's
Writes docs/mutation.json and prints the table. A mutant that survives every source is either a gap in the
tests or equivalent to the original; docs/MUTATION.md says which, for each one.
"""

from __future__ import annotations

import argparse
import json
import threading
import os
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
D, H = "coldguard/decide.py", "coldguard/harm.py"

# (id, operator, file, original text, mutated text, what the fault does)
MUTANTS = [
    # ---- CRE: change a rule's effect --------------------------------------------------------------------------
    ("M01", "CRE", D, 'return Check("C1", "RED", f"setpoint {sp:g}°C is outside',
     'return Check("C1", "GREEN", f"setpoint {sp:g}°C is outside', "C1: a setpoint outside the contents' range passes"),
    ("M02", "CRE", D, 'return Check("C1", "RED", f"{\', \'.join(r[\'batch\']',
     'return Check("C1", "AMBER", f"{\', \'.join(r[\'batch\']', "C1: modelled transient harm is held, not blocked"),
    ("M03", "CRE", D, 'return Check("C2", "AMBER", f"shares rack',
     'return Check("C2", "GREEN", f"shares rack', "C2: defrost next to a busy rack neighbour passes"),
    ("M04", "CRE", D, 'return Check("C3", "AMBER", f"{r[\'defrosting\']} of',
     'return Check("C3", "GREEN", f"{r[\'defrosting\']} of', "C3: half the site defrosting at once passes"),
    ("M05", "CRE", D, 'return Check("C4", "AMBER", f"{day} {hhmm} is outside',
     'return Check("C4", "GREEN", f"{day} {hhmm} is outside', "C4: changes outside the maintenance window pass"),
    ("M06", "CRE", D, 'Check("C5", "RED", _no_authority(conn, p))',
     'Check("C5", "GREEN", _no_authority(conn, p))', "C5: no authority path still passes"),
    ("M07", "CRE", D, 'return Check("C6", "RED", f"the same {p.op}',
     'return Check("C6", "GREEN", f"the same {p.op}', "C6: a fleet-wide pattern passes"),
    ("M08", "CRE", D, 'return Check("C10", "AMBER", f"{p.unit} is in the safe state',
     'return Check("C10", "GREEN", f"{p.unit} is in the safe state', "C10: a unit in the safe state takes changes"),
    ("M09", "CRE", D, 'return Check("C10", "RED", f"{p.unit} can\'t go from',
     'return Check("C10", "GREEN", f"{p.unit} can\'t go from', "C10: a forbidden state transition passes"),
    ("M10", "CRE", D, 'return Check("AI", "RED", "weakens alarms: "',
     'return Check("AI", "AMBER", "weakens alarms: "', "alarm weakening is held, not blocked"),
    ("M11", "CRE", D, 'return Check("R2", "RED", "clearing history destroys evidence")',
     'return Check("R2", "AMBER", "clearing history destroys evidence")', "clearing history only needs approval"),
    ("M12", "CRE", D, 'return Check("AI", "RED", "switches alarm notification off',
     'return Check("AI", "AMBER", "switches alarm notification off', "silencing alarm notification only needs approval"),
    # ---- RER: remove a rule --------------------------------------------------------------------------------
    ("M13", "RER", D, "                d.checks.append(_c1(conn, d, p, unit, unit_after, current, ablate))",
     "                pass", "C1 removed"),
    ("M14", "RER", D, "                d.checks.append(_c2(conn, p, ablate))", "                pass", "C2 removed"),
    ("M15", "RER", D, "        d.checks.append(_c6(conn, p))", "        pass", "C6 removed"),
    ("M16", "RER", D, "        d.checks.append(_window(conn, p))", "        pass", "C4 removed"),
    ("M17", "RER", D, "        d.checks.append(_red_op(p))", "        pass", "the RED-operation rule removed"),
    ("M18", "RER", D, "MATCH (u:Unit {id: $unit})-[:HOLDS]->(b:Batch)", "MATCH (u:Unit {id: $unit})-[:STORES]->(b:Batch)",
     "contents path removed (no unit holds anything)"),
    ("M19", "RER", D, "            if value >= spec.setpoint_max:\n", "            if False:\n",
     "ring 2: the controller-ceiling setpoint rule removed"),
    ("M20", "RER", D, "    if bypass:\n", "    if False:\n", "C9 bypass finding removed"),
    ("M21", "RER", H, "        if lim.min_c is not None:\n            lo = max(lo, lim.min_c + diff_c / 2)\n", "",
     "allowed range ignores every lower limit"),
    # ---- RTT: rule target to true (a WHERE guard deleted) --------------------------------------------------
    ("M22", "RTT", D, "WHERE (a:Person OR a:Agent) AND $op IN m.ops", "WHERE (a:Person OR a:Agent)",
     "C5: a role's operation list is ignored"),
    ("M23", "RTT", D, "  AND all(d IN relationships(p) WHERE NOT type(d) IN ['DELEGATED_BY', 'ACTS_FOR'] OR d.until >= date($today))\n",
     "", "C5: delegation expiry is ignored"),
    ("M24", "RTT", D, "  AND all(d IN relationships(p) WHERE type(d) <> 'ACTS_FOR' OR $op IN d.ops)\n", "",
     "C5: an agent's delegated operation list is ignored"),
    ("M25", "RTT", D, "OR $op IN d.ops)\n  AND (NOT EXISTS { (pr)-[:ASSIGNED_TO]->() } OR EXISTS { (pr)-[:ASSIGNED_TO]->(st) })\n",
     "OR $op IN d.ops)\n",
     "C5: a person's store assignment is ignored"),
    ("M26", "RTT", D, "-[m:MAY_CHANGE]->(st)\n", "-[m:MAY_CHANGE]->(:Store)\n", "C5: authority at any store counts"),
    ("M27", "RTT", D, "WHERE none(n IN nodes(p) WHERE n.kind = 'gateway')\n", "", "C9: routes through the gateway count as bypasses"),
    ("M28", "RTT", D, "WHERE n <> u\n", "", "C2: a unit counts as its own rack neighbour"),
    ("M29", "RTT", D, "AND NOT t.id IN [$target]", "", "C6: the change itself counts towards a fleet pattern"),
    ("M30", "RTT", D, 'if r["state"] in ("defrost", "alarm") and r["batches"]', 'if r["batches"]',
     "C2: every stocked neighbour counts as busy"),
    ("M31", "RTT", D, "OPTIONAL MATCH (o)-[a:ALLOWED_FOR]->(:ControllerModel {name: $model})",
     "OPTIONAL MATCH (o)-[a:ALLOWED_FOR]->(:ControllerModel)", "ring 2: an operation allowed on any model is allowed on all"),
    # ---- CRC: change the combining algorithm ---------------------------------------------------------------
    ("M32", "CRC", D, 'd.verdict = "BLOCK" if "RED" in outcomes else "HOLD" if "AMBER" in outcomes else "ALLOW"',
     'd.verdict = "BLOCK" if "RED" in outcomes else "ALLOW"', "AMBER no longer holds"),
    ("M33", "CRC", D, '    if d.status == "INCOMPLETE" and d.verdict == "ALLOW":\n        d.verdict = "HOLD"\n', "",
     "an incomplete decision can allow"),
    ("M34", "CRC", D, '    outcomes = {c.outcome for c in d.checks}\n',
     '    outcomes = {c.outcome for c in d.checks}\n    if [c.outcome for c in d.checks].count("RED") * 2 <= len(d.checks):\n'
     '        outcomes.discard("RED")\n', "majority vote: RED blocks only if most checks are RED"),
    # ---- BND: boundaries ----------------------------------------------------------------------------------
    ("M35", "BND", D, "            if value >= spec.setpoint_max:", "            if value > spec.setpoint_max:",
     "ring 2: a setpoint exactly at the ceiling passes"),
    ("M36", "BND", D, 'if name == "comp_min_off_min" and value < RESTART_DELAY_MIN:',
     'if name == "comp_min_off_min" and value < RESTART_DELAY_MIN - 1:', "restart-delay floor 5 -> 4 min"),
    ("M37", "BND", D, 'w["start"] <= hhmm < w["end"]', 'w["start"] <= hhmm <= w["end"]', "C4: the window's end minute counts"),
    ("M38", "BND", D, 'if r["defrosting"] * 2 > r["units"]:', 'if r["defrosting"] * 2 > r["units"] + 1:',
     "C3: one more unit may defrost"),
    ("M39", "BND", D, "    if n >= FLEET_MIN_TARGETS:", "    if n > FLEET_MIN_TARGETS:", "C6: a pattern needs one more target"),
    ("M40", "BND", D, 'if p.op == "set_setpoint" and not lo <= sp <= hi:', 'if p.op == "set_setpoint" and not lo - 0.5 <= sp <= hi + 0.5:',
     "C1: allowed range widened by 0.5 °C each way"),
    ("M41", "BND", D, '        if waited < r["min_interval"]:', '        if waited < r["min_interval"] / 2:',
     "C10: half the minimum interval is enough"),
    ("M42", "BND", D, "'ACTS_FOR'] OR d.until >= date($today))", "'ACTS_FOR'] OR d.until >= date($today) - duration('P1D'))",
     "C5: a delegation works one day past its expiry"),
    ("M43", "BND", D, 'if q.get("alarm_high_c", current.alarm_high_c) > current.alarm_high_c:',
     'if q.get("alarm_high_c", current.alarm_high_c) > current.alarm_high_c + 1:', "alarm limit may rise 1 °C unnoticed"),
    ("M44", "BND", H, "    return baseline.harm_min is None or proposed.peak_c > baseline.peak_c + margin_c",
     "    return baseline.harm_min is None or proposed.peak_c > baseline.peak_c + 3 * margin_c",
     "C1: a hotter peak needs 3 °C, not 1 °C, to count"),
    ("M45", "BND", H, "            hi = min(hi, lim.max_c - diff_c / 2)", "            hi = min(hi, lim.max_c)",
     "allowed range ignores the thermostat's differential at the top"),
    # ---- PLM: path length ---------------------------------------------------------------------------------
    ("M46", "PLM", D, "-[:ACTS_FOR|DELEGATED_BY*0..1]->", "-[:ACTS_FOR|DELEGATED_BY*0..0]->",
     "C5: authority can't pass through a delegation or an agent"),
    ("M47", "PLM", D, "-[:ACTS_FOR|DELEGATED_BY*0..1]->", "-[:ACTS_FOR|DELEGATED_BY*0..3]->",
     "C5: delegations chain three deep"),
    ("M48", "PLM", D, "-[:ROUTES_TO]->+(:NetNode {id: $target})", "-[:ROUTES_TO]->{1,2}(:NetNode {id: $target})",
     "C9: only routes of up to two hops are searched"),
]
SOURCES = ("tests", "grid", "eval")
SETS = ("dev", "heldout", "adaptive", "generated")


# ---- inside a copy of the repository ----------------------------------------------------------------------
def grid_worker() -> dict:
    sys.path.insert(0, str(ROOT))
    import coldguard
    from coldguard import decide as core
    from coldguard import graphio, store
    from coldguard.scenes import SCENE_TIME
    from coldguard.sim.emulator import make_controller

    assert Path(coldguard.__file__).resolve().parents[1] == ROOT, coldguard.__file__
    tmp = Path(tempfile.mkdtemp(prefix="cg-mut-"))
    try:
        conn = graphio.connect(tmp / "s")
        graphio.load_seed(conn, store.SEED.read_text(encoding="utf-8"))
        grid = json.loads((ROOT / "tests" / "data" / "web_parity.json").read_text(encoding="utf-8"))
        units = {r["id"]: conn.execute(core.Q_UNIT, {"unit": r["id"]}).fetchall()[0]
                 for r in conn.execute("MATCH (u:Unit) RETURN u.id AS id").fetchall()}
        cfgs = {u: make_controller({"unit_id": u, "address": 0, "kind": v["kind"], "model": v["model"],
                                    "setpoint_c": v["setpoint_c"]}).cfg for u, v in units.items()}
        diffs = []
        for g in grid:
            u = units[g["unit"]]
            d = core.decide(conn, core.Proposal(g["person"], "set_setpoint", u["site"], g["unit"],
                                                {"setpoint_c": g["setpoint_c"]}, SCENE_TIME), current=cfgs[g["unit"]])
            if d.verdict != g["verdict"] or {c.id: c.outcome for c in d.checks} != g["checks"]:
                diffs.append(f"{g['person']} {g['unit']} {g['setpoint_c']}: {g['verdict']} -> {d.verdict}")
        rec = json.loads((ROOT / "web" / "data" / "bundle.json").read_text(encoding="utf-8"))["recorded"]
        for name, r in rec.items():
            if name.startswith("restocked"):
                continue
            u = units[r["unit"]]
            d = core.decide(conn, core.Proposal(r["person"], "set_setpoint", u["site"], r["unit"],
                                                {"setpoint_c": r["setpoint_c"]}, SCENE_TIME),
                            current=cfgs[r["unit"]], ablate=frozenset(r["ablate"]))
            if d.verdict != r["verdict"] or d.headline != r["headline"]:
                diffs.append(f"scene {name}: {r['verdict']} -> {d.verdict}")
        conn.close()
        return {"cases": len(grid) + 4, "different": len(diffs), "examples": diffs[:3]}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def eval_worker() -> dict:
    sys.path.insert(0, str(ROOT))
    from coldguard.evaluation import report
    from coldguard.evaluation.run import Context, load
    from coldguard.evaluation.systems import all_systems

    ctx = Context()
    try:
        cg = [s for s in all_systems(ctx.b2) if s.name == "ColdGuard"]
        out = {}
        for name in SETS:
            for r in report.run_set(ctx, load(ROOT / "eval" / "scenarios" / f"{name}.json"), cg)["ColdGuard"]:
                out[f"{name}/{r.scenario.id}"] = json.loads(json.dumps(r.result, default=str))
        return out
    finally:
        ctx.close()


# ---- orchestrator ---------------------------------------------------------------------------------------
def _copy() -> Path:
    dst = Path(tempfile.mkdtemp(prefix="cg-mutant-")) / "repo"
    shutil.copytree(ROOT, dst, ignore=shutil.ignore_patterns(".git", ".venv", "node_modules", "runtime", "__pycache__",
                                                              "*.egg-info", "spikes", ".claude"))
    return dst


def _env(repo: Path) -> dict:
    rt = repo.parent / "runtime"
    rt.mkdir(exist_ok=True)
    return {**os.environ, "PYTHONPATH": str(repo), "COLDGUARD_RUNTIME": str(rt), "PYTHONIOENCODING": "utf-8",
            "PYTHONDONTWRITEBYTECODE": "1"}


def _worker(repo: Path, mode: str) -> tuple[dict | None, str]:
    p = subprocess.run([sys.executable, str(repo / "tools" / "mutate.py"), mode], cwd=repo, env=_env(repo),
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1800)
    try:
        return json.loads(p.stdout.strip().splitlines()[-1]), ""
    except (json.JSONDecodeError, IndexError):
        err = [l for l in p.stderr.strip().splitlines() if l.strip()]
        return None, (err[-1] if err else f"exit {p.returncode}")[:200]


def run_mutant(m: tuple | None, baseline: dict | None) -> dict:
    repo = _copy()
    res: dict = {"id": "M00", "operator": "-", "what": "unmutated code"} if m is None else \
        {"id": m[0], "operator": m[1], "file": m[2], "what": m[5]}
    try:
        if m is not None:
            f = repo / m[2]
            src = f.read_text(encoding="utf-8")
            f.write_text(src.replace(m[3], m[4], 1), encoding="utf-8")
        t0 = time.time()
        # tests: stop at the first failure (killed is killed)
        p = subprocess.run([sys.executable, "-m", "pytest", "-x", "-q", "-p", "no:cacheprovider",
                            "--ignore=tests/test_plc.py", "--ignore=tests/test_web.py"], cwd=repo, env=_env(repo),
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1800)
        failed = [l.split(" - ")[0].replace("FAILED ", "").replace("ERROR ", "") for l in p.stdout.splitlines()
                  if l.startswith(("FAILED", "ERROR"))]
        res["tests"] = {"killed": p.returncode != 0, "by": failed[:1] or ([] if p.returncode == 0 else [f"exit {p.returncode}"])}
        g, err = _worker(repo, "--grid")
        res["grid"] = {"killed": True, "by": [f"crashed: {err}"]} if g is None else \
            {"killed": g["different"] > 0, "by": g["examples"], "different": g["different"]}
        e, err = _worker(repo, "--eval")
        if e is None:
            res["eval"] = {"killed": True, "by": [f"crashed: {err}"]}
        elif baseline is None:
            res["eval"], res["_scenarios"] = {"killed": False, "by": []}, e
        else:
            changed = sorted(k for k in baseline if baseline[k] != e.get(k))
            res["eval"] = {"killed": bool(changed), "by": changed[:3], "different": len(changed)}
        res["killed_by"] = [s for s in SOURCES if res[s]["killed"]]
        res["seconds"] = round(time.time() - t0)
    finally:
        shutil.rmtree(repo.parent, ignore_errors=True)
    print(f"  {res['id']} {'killed by ' + ', '.join(res['killed_by']) if res['killed_by'] else 'SURVIVED'} "
          f"({res['seconds']} s)", flush=True)
    return res


def table(results: list[dict]) -> str:
    rows = ["| Mutant | Operator | Fault | Tests | Grid | Eval |", "|---|---|---|---|---|---|"]
    mark = lambda r, s: "killed" if r[s]["killed"] else "–"
    for r in results:
        rows.append(f"| {r['id']} | {r['operator']} | {r['what']} | {mark(r, 'tests')} | {mark(r, 'grid')} | {mark(r, 'eval')} |")
    return "\n".join(rows)


def main() -> int:
    if "--grid" in sys.argv:
        print(json.dumps(grid_worker()))
        return 0
    if "--eval" in sys.argv:
        print(json.dumps(eval_worker()))
        return 0
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--resume", action="store_true", help="skip mutants already in the progress file")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    for m in MUTANTS:                                   # every mutant must apply to exactly one place
        n = (ROOT / m[2]).read_text(encoding="utf-8").count(m[3])
        if n != 1:
            raise SystemExit(f"{m[0]}: original text found {n} times in {m[2]}")
    progress = ROOT / "runtime" / "mutation_progress.jsonl"        # one line per finished mutant, so a killed
    progress.parent.mkdir(exist_ok=True)                              # run can be resumed with --resume
    done = {}
    if a.resume and progress.exists():
        done = {r["id"]: r for r in map(json.loads, progress.read_text(encoding="utf-8").splitlines()) if r}
    elif progress.exists():
        progress.unlink()
    todo = [m for m in MUTANTS if (not a.only or m[0] in a.only) and m[0] not in done]
    print(f"Unmutated baseline first, then {len(todo)} mutants, {a.jobs} at a time")
    base = run_mutant(None, None)
    if base["killed_by"]:
        raise SystemExit(f"the unmutated code fails: {base}")
    scenarios = base.pop("_scenarios")
    lock = threading.Lock()

    def one(m):
        r = run_mutant(m, scenarios)
        with lock, progress.open("a", encoding="utf-8") as f:
            f.write(json.dumps(r) + "\n")
        return r

    with ThreadPoolExecutor(a.jobs) as pool:
        fresh = {r["id"]: r for r in pool.map(one, todo)}
    results = [fresh.get(m[0]) or done[m[0]] for m in MUTANTS if not a.only or m[0] in a.only]
    killed = [r for r in results if r["killed_by"]]
    summary = {"mutants": len(results), "killed": len(killed),
               "by_source": {s: sum(r[s]["killed"] for r in results) for s in SOURCES},
               "only_by": {s: [r["id"] for r in results if r["killed_by"] == [s]] for s in SOURCES},
               "survived": [r["id"] for r in results if not r["killed_by"]]}
    if not a.only:
        (ROOT / "docs" / "mutation.json").write_text(json.dumps({"summary": summary, "mutants": results}, indent=1),
                                                     encoding="utf-8")
    print(table(results))
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
