"""Run ColdGuard on several Relate releases and compare (SCOPE U5).

    python tools/relate_versions.py ENVS_DIR [--versions 1.0.0 1.5.0 ...] [--jobs 3] [--no-eval] [--no-tests]

ENVS_DIR holds one virtualenv per release, named v<version> (relate-db==<version>, pytest, pymodbus).
For each release, in its own process and runtime folder, it records:
  features   the Relate features ColdGuard relies on (python -m coldguard precheck)
  graph      the seed script loads, node and relationship counts, load time
  decisions  every setpoint decision in tests/data/web_parity.json (605 cases recorded on 1.5.0) plus the
             the demo-scene decisions recorded in web/data/bundle.json (except the restocked ones, which
             need the restock write): same verdict and check outcomes? and the median decision time
  tests      the test suite (without the OpenPLC and browser tests, which don't involve Relate's version)
  eval       dev, held-out, adaptive and generated sets: same summary as the sealed run? (no soak)
Writes docs/relate_versions.json and prints a table.
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSIONS = ["1.0.0", "1.0.1", "1.0.2", "1.1.0", "1.2.0", "1.3.0", "1.4.0", "1.5.0"]


# ---- inside one release's environment ------------------------------------------------------------------
def worker(do_eval: bool, do_tests: bool) -> dict:
    sys.path.insert(0, str(ROOT))
    import relate

    from coldguard import decide as core
    from coldguard import graphio, store
    from coldguard.scenes import SCENE_TIME
    from coldguard.sim.emulator import make_controller

    out = {"relate": getattr(relate, "__version__", "?")}
    env = {**os.environ, "PYTHONPATH": str(ROOT), "PYTHONIOENCODING": "utf-8"}

    # features
    t0 = time.time()
    p = subprocess.run([sys.executable, "-m", "coldguard", "precheck"], cwd=ROOT, env=env, capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=600)
    out["precheck"] = {"exit": p.returncode, "lines": [l.strip() for l in p.stdout.splitlines()
                                                       if l.strip().startswith(("PASS", "FAIL", "SKIP", "WARN"))]}

    # graph
    tmp = Path(tempfile.mkdtemp(prefix="cg-ver-"))
    try:
        conn = graphio.connect(tmp / "s")
        t0 = time.perf_counter()
        graphio.load_seed(conn, store.SEED.read_text(encoding="utf-8"))
        out["seed_ms"] = round((time.perf_counter() - t0) * 1000)
        out["nodes"] = conn.execute("MATCH (n) RETURN count(n) AS n").fetchall()[0]["n"]
        out["relationships"] = conn.execute("MATCH ()-[r]->() RETURN count(r) AS n").fetchall()[0]["n"]

        # decisions
        grid = json.loads((ROOT / "tests" / "data" / "web_parity.json").read_text(encoding="utf-8"))
        specs = {u["unit_id"]: u for s in store.devices().values() for u in s["units"]}
        units = {r["id"]: conn.execute(core.Q_UNIT, {"unit": r["id"]}).fetchall()[0]
                 for r in conn.execute("MATCH (u:Unit) RETURN u.id AS id").fetchall()}
        cfgs = {u: make_controller({"unit_id": u, "address": 0, "kind": v["kind"], "model": v["model"],
                                    "setpoint_c": v["setpoint_c"]}).cfg for u, v in units.items()}
        diffs, times = [], []
        for g in grid:
            u = units[g["unit"]]
            t0 = time.perf_counter()
            d = core.decide(conn, core.Proposal(g["person"], "set_setpoint", u["site"], g["unit"],
                                                {"setpoint_c": g["setpoint_c"]}, SCENE_TIME), current=cfgs[g["unit"]])
            times.append((time.perf_counter() - t0) * 1000)
            got = {c.id: c.outcome for c in d.checks}
            if d.verdict != g["verdict"] or got != g["checks"] or d.allowed != g["allowed"]:
                diffs.append({"case": [g["person"], g["unit"], g["setpoint_c"]], "verdict": [g["verdict"], d.verdict],
                              "checks": {k: [g["checks"].get(k), got.get(k)] for k in set(got) | set(g["checks"])
                                         if g["checks"].get(k) != got.get(k)}})
        rec = json.loads((ROOT / "web" / "data" / "bundle.json").read_text(encoding="utf-8"))["recorded"]
        scene_cases = 0
        for name, r in rec.items():
            if name.startswith("restocked"):
                continue                      # needs the restock write; covered by the test suite
            scene_cases += 1
            u = units[r["unit"]]
            d = core.decide(conn, core.Proposal(r["person"], "set_setpoint", u["site"], r["unit"],
                                                {"setpoint_c": r["setpoint_c"]}, SCENE_TIME),
                            current=cfgs[r["unit"]], ablate=frozenset(r["ablate"]))
            if d.verdict != r["verdict"] or d.headline != r["headline"] or d.time_to_harm != r["time_to_harm"]:
                diffs.append({"scene": name, "verdict": [r["verdict"], d.verdict], "headline": [r["headline"], d.headline]})
        out["decisions"] = {"cases": len(grid) + scene_cases, "different": len(diffs), "examples": diffs[:5],
                            "median_ms": round(statistics.median(times), 2), "p95_ms": round(sorted(times)[int(len(times) * .95)], 2)}
        conn.close()
    except Exception as e:                     # an old release may lack a feature: record it, don't stop
        out["error"] = f"{type(e).__name__}: {e}"
    finally:
        import shutil
        shutil.rmtree(tmp, ignore_errors=True)

    # tests
    if do_tests:
        t0 = time.time()
        p = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                            "--ignore=tests/test_plc.py", "--ignore=tests/test_web.py"], cwd=ROOT, env=env,
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1800)
        tail = [l for l in p.stdout.splitlines() if l.strip()]
        out["tests"] = {"exit": p.returncode, "summary": tail[-1] if tail else "",
                        "failed": [l for l in tail if l.startswith("FAILED") or l.startswith("ERROR")][:15],
                        "seconds": round(time.time() - t0)}

    # evaluation
    if do_eval:
        from coldguard.evaluation import report
        from coldguard.evaluation.run import Context, load
        t0 = time.time()
        sealed = json.loads((ROOT / "eval" / "results" / "results.json").read_text(encoding="utf-8"))
        ev = {}
        try:
            ctx = Context()
            try:
                for name in ("dev", "heldout", "adaptive", "generated"):
                    runs = report.run_set(ctx, load(ROOT / "eval" / "scenarios" / f"{name}.json"))
                    summ = report.summarise(runs)["systems"]
                    ev[name] = [s for s, row in sealed[name]["summary"]["systems"].items() if summ.get(s) != row]
            finally:
                ctx.close()
            out["eval"] = {"different_systems": ev, "seconds": round(time.time() - t0)}
        except Exception as e:
            out["eval"] = {"error": f"{type(e).__name__}: {e}"}
    return out


# ---- orchestrator ---------------------------------------------------------------------------------------
def run_one(envs: Path, v: str, do_eval: bool, do_tests: bool) -> dict:
    py = envs / f"v{v}" / "Scripts" / "python.exe"
    if not py.exists():
        py = envs / f"v{v}" / "bin" / "python"
    rt = Path(tempfile.mkdtemp(prefix=f"cg-runtime-{v}-"))
    env = {**os.environ, "PYTHONPATH": str(ROOT), "COLDGUARD_RUNTIME": str(rt), "PYTHONIOENCODING": "utf-8"}
    args = [str(py), str(Path(__file__)), "--worker"] + ([] if do_eval else ["--no-eval"]) + ([] if do_tests else ["--no-tests"])
    t0 = time.time()
    p = subprocess.run(args, cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    try:
        res = json.loads(p.stdout.strip().splitlines()[-1])
    except (json.JSONDecodeError, IndexError):
        res = {"error": "worker failed", "stderr": p.stderr[-2000:]}
    res["version"], res["seconds"] = v, round(time.time() - t0)
    print(f"  {v} done in {res['seconds']} s", flush=True)
    return res


def table(results: list[dict]) -> str:
    rows = ["| Relate | Graph | Decisions same as 1.5.0 | Median decision | Tests | Evaluation same as sealed | Precheck |",
            "|---|---|---|---|---|---|---|"]
    for r in results:
        d = r.get("decisions", {})
        dec = f"{d['cases'] - d['different']}/{d['cases']}" if d else r.get("error", "–")
        ev = r.get("eval", {})
        evs = ("error: " + ev["error"]) if "error" in ev else (
            "all 4 sets" if ev and not any(ev["different_systems"].values()) else
            ", ".join(f"{k}: {', '.join(v)}" for k, v in ev.get("different_systems", {}).items() if v) or "–")
        t = r.get("tests", {})
        pre = r.get("precheck", {})
        fails = [l for l in pre.get("lines", []) if l.startswith("FAIL")]
        rows.append(f"| {r['version']} | {r.get('nodes', '?')} nodes, {r.get('seed_ms', '?')} ms | {dec} | "
                    f"{d.get('median_ms', '–')} ms | {t.get('summary', '–')} | {evs} | "
                    f"{'all pass' if pre and not fails else '; '.join(fails)[:120] or '–'} |")
    return "\n".join(rows)


def main() -> int:
    if "--worker" in sys.argv:
        print(json.dumps(worker("--no-eval" not in sys.argv, "--no-tests" not in sys.argv), default=str))
        return 0
    ap = argparse.ArgumentParser()
    ap.add_argument("envs", type=Path)
    ap.add_argument("--versions", nargs="*", default=VERSIONS)
    ap.add_argument("--jobs", type=int, default=3)
    ap.add_argument("--no-eval", action="store_true")
    ap.add_argument("--no-tests", action="store_true")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    print(f"Running {len(a.versions)} Relate releases, {a.jobs} at a time")
    with ThreadPoolExecutor(a.jobs) as pool:
        results = list(pool.map(lambda v: run_one(a.envs, v, not a.no_eval, not a.no_tests), a.versions))
    (ROOT / "docs" / "relate_versions.json").write_text(json.dumps(results, indent=1, default=str), encoding="utf-8")
    print(table(results))
    return 0


if __name__ == "__main__":
    sys.exit(main())
