"""Day-1 spike 2: directory store as the runtime store, clone to .rl, read-only reopen."""
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile

import relate

tmp = tempfile.mkdtemp()
dstore = os.path.join(tmp, "runtime_store")  # directory store (no .rl suffix)
snap = os.path.join(tmp, "fleet.rl")
results = {}

conn = relate.connect(dstore)
conn.execute("CREATE (:Store {id:'s1'})-[:HAS_RACK]->(:Rack {id:'r1'})-[:COOLS]->(:Unit {id:'u1'})")
conn.commit()
results["dir_store_files"] = sorted(os.listdir(dstore))[:8]

# While the writer holds the directory store, can another process read it?
probe = (
    "import relate,sys\n"
    "try:\n"
    "    c = relate.connect(sys.argv[1], read_only=True)\n"
    "    print('opened', c.execute('MATCH (n) RETURN count(n) AS n').fetchall())\n"
    "except Exception as e:\n"
    "    print('refused:', type(e).__name__, str(e)[:120])\n"
)
r = subprocess.run([sys.executable, "-c", probe, dstore], capture_output=True, text=True, timeout=60)
results["dir_store_read_while_writer_open"] = (r.stdout + r.stderr).strip()
conn.close()

# Snapshot with the CLI if present.
relate_cli = shutil.which("relate")
results["relate_cli"] = relate_cli
if relate_cli:
    r = subprocess.run([relate_cli, "clone", dstore, snap], capture_output=True, text=True, timeout=120)
    results["clone"] = (r.returncode, (r.stdout + r.stderr).strip()[:200])
    if os.path.exists(snap):
        h1 = hashlib.sha256(open(snap, "rb").read()).hexdigest()
        c = relate.connect(snap, read_only=True)
        results["snapshot_rows"] = c.execute("MATCH (n) RETURN count(n) AS n").fetchall()
        c.close()
        h2 = hashlib.sha256(open(snap, "rb").read()).hexdigest()
        results["read_only_open_leaves_file_unchanged"] = h1 == h2

for k, v in results.items():
    print(f"{k}: {v}")
shutil.rmtree(tmp, ignore_errors=True)
