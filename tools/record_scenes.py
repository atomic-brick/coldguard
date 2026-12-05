"""Record every scene as a terminal capture, banked in case a live run fails while filming (SCOPE risk table).

    python tools/record_scenes.py [OUT_DIR] [--scenes attack bypass ...]

For each scene it runs `python -m coldguard scene NAME` (plus `why U07` and `planted`) and writes two files:
NAME.cast, an asciinema v2 recording with the real timing (play it with `asciinema play` or the asciinema web
player), and NAME.txt, the plain text. Defaults to docs/recordings/. The OpenPLC scene is recorded only if a
PLC is running.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def record(args: list[str], name: str, out_dir: Path) -> float:
    env = {**os.environ, "PYTHONUNBUFFERED": "1", "PYTHONIOENCODING": "utf-8"}
    cmd = [sys.executable, "-m", "coldguard", *args]
    header = {"version": 2, "width": 120, "height": 40, "timestamp": int(time.time()),
              "title": f"ColdGuard: python -m coldguard {' '.join(args)}", "env": {"TERM": "xterm-256color"}}
    events, text = [[0.0, "o", f"$ python -m coldguard {' '.join(args)}\r\n"]], []
    t0 = time.monotonic()
    p = subprocess.Popen(cmd, cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                         encoding="utf-8", errors="replace")
    for line in p.stdout:
        events.append([round(time.monotonic() - t0, 3), "o", line.rstrip("\n") + "\r\n"])
        text.append(line.rstrip("\n"))
    if p.wait() != 0:
        raise SystemExit(f"{name}: exit {p.returncode}\n" + "\n".join(text[-20:]))
    (out_dir / f"{name}.cast").write_text("\n".join(json.dumps(e, ensure_ascii=False) for e in [header, *events]) + "\n",
                                          encoding="utf-8")
    (out_dir / f"{name}.txt").write_text(f"$ python -m coldguard {' '.join(args)}\n" + "\n".join(text) + "\n",
                                         encoding="utf-8")
    return time.monotonic() - t0


def main() -> int:
    from coldguard.cli import OPTIONAL_SCENES, SCENE_ORDER
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    argv = sys.argv[1:]
    only = argv[argv.index("--scenes") + 1:] if "--scenes" in argv else None
    argv = argv[:argv.index("--scenes")] if "--scenes" in argv else argv
    out_dir = Path(argv[0]) if argv else ROOT / "docs" / "recordings"
    out_dir.mkdir(parents=True, exist_ok=True)
    jobs = [(["scene", s], s) for s in SCENE_ORDER] + [(["why", "U07"], "why-U07"), (["planted"], "planted")]
    try:
        from tests.test_plc import _plc_running
        if _plc_running():
            jobs += [(["scene", s], s) for s in OPTIONAL_SCENES]
    except Exception:                                            # noqa: BLE001
        pass
    for args, name in jobs:
        if only and name not in only:
            continue
        print(f"  {name:<14} {record(args, name, out_dir):6.1f} s", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
