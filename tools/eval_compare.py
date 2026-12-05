"""Rerun the evaluation on the current code into another folder and compare its tables with the sealed run.

    python tools/eval_compare.py OUT_DIR [--soak-weeks N]

The sealed results in eval/results are never touched."""

import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from coldguard.evaluation import main as ev  # noqa: E402


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")     # Windows consoles default to cp1252
    out = Path(sys.argv[1]).resolve()
    weeks = int(sys.argv[sys.argv.index("--soak-weeks") + 1]) if "--soak-weeks" in sys.argv else 4
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(ROOT / "eval", out, ignore=shutil.ignore_patterns("results"))
    (out / "results").mkdir()
    ev.EVAL = out
    ev.run_all(print, soak_weeks=weeks)
    sealed = json.loads((ROOT / "eval" / "results" / "results.json").read_text(encoding="utf-8"))
    now = json.loads((out / "results" / "results.json").read_text(encoding="utf-8"))
    diffs = []
    for name in [k for k in sealed if k not in ("meta", "soak")]:
        if name not in now:
            continue
        for sysname, row in sealed[name]["summary"]["systems"].items():
            if now[name]["summary"]["systems"].get(sysname) != row:
                diffs.append(f"{name}/{sysname}: sealed {row} now {now[name]['summary']['systems'].get(sysname)}")
    if "soak" in sealed and "soak" in now and sealed["soak"]["per_store_month"] != now["soak"]["per_store_month"]:
        diffs.append(f"soak: sealed {sealed['soak']['per_store_month']} now {now['soak']['per_store_month']}")
    print("\nSame summary for every set and system as the sealed run." if not diffs else
          "\nDifferences from the sealed run:\n  " + "\n  ".join(diffs))
    return 1 if diffs else 0


if __name__ == "__main__":
    sys.exit(main())
