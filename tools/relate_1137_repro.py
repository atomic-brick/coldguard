"""Minimal reproduction of relatedb/relate issue #1137, standalone (only `pip install relate-db`).

    python tools/relate_1137_repro.py

A .rl store that one process has open for writing can't be opened read-only by a second process, so a
dashboard or an MCP server can't read a .rl file the watchdog is writing. A directory store can. The script
opens each kind of store as a writer, starts a second process that opens it with read_only=True, and prints
what that process got. It touches nothing outside a temporary folder.
"""

import shutil
import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path

import relate

READER = textwrap.dedent("""
    import sys, relate
    try:
        c = relate.connect(sys.argv[1], read_only=True)
        print("opened, nodes =", c.execute("MATCH (n) RETURN count(n) AS n").fetchall()[0]["n"])
    except Exception as e:
        print("refused:", type(e).__name__, str(e)[:200])
""")


def trial(path: Path) -> str:
    w = relate.connect(str(path))
    try:
        w.execute("CREATE (:Probe {n: 1})")
        if hasattr(w, "commit"):
            w.commit()
        r = subprocess.run([sys.executable, "-c", READER, str(path)], capture_output=True, text=True, timeout=60)
        return (r.stdout or r.stderr).strip().splitlines()[-1]
    finally:
        w.close()


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="relate-1137-"))
    try:
        print(f"relate-db {getattr(relate, '__version__', '?')}, Python {sys.version.split()[0]}, {sys.platform}")
        print(f"  .rl file store, writer open  -> second process read-only: {trial(tmp / 'store.rl')}")
        print(f"  directory store, writer open -> second process read-only: {trial(tmp / 'store_dir')}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
