"""Day-1 spike: confirm the Relate features ColdGuard depends on."""
import os
import shutil
import subprocess
import sys
import tempfile

import relate

tmp = tempfile.mkdtemp()
store = os.path.join(tmp, "t.rl")
results = {}

# 1. Build a tiny graph and commit it.
conn = relate.connect(store)
conn.execute(
    "CREATE (:Unit {id:'u1', setpoint:2.0})-[:HOLDS]->(:Batch {id:'b1'})"
    "-[:OF]->(:Product {name:'milk'})-[:IN]->(:Category {name:'chilled'})"
    "-[:REQUIRES]->(:Requirement {max_c:5.0})"
)
conn.commit()

# 2. Dry run: write inside a transaction, read the uncommitted change, roll back.
conn.autocommit = False
conn.execute("MATCH (u:Unit {id:'u1'}) SET u.setpoint = $sp", {"sp": 50.0})
inside = conn.execute(
    "MATCH (u:Unit {id:'u1'})-[:HOLDS]->()-[:OF]->()-[:IN]->()-[:REQUIRES]->(r) "
    "RETURN u.setpoint AS sp, u.setpoint > r.max_c AS harm"
).fetchall()
conn.rollback()
after = conn.execute("MATCH (u:Unit {id:'u1'}) RETURN u.setpoint").fetchall()
results["dry_run_sees_change"] = inside
results["after_rollback"] = after

# 3. Quantified path pattern.
qpp = conn.execute(
    "MATCH (u:Unit)(()-[]->()){4}(r:Requirement) RETURN u.id, r.max_c"
).fetchall()
results["quantified_path"] = qpp

# 4. Locking: can another process open the .rl read-only while we hold it writable?
probe = (
    "import relate,sys\n"
    "try:\n"
    "    c = relate.connect(sys.argv[1], read_only=True); print('opened')\n"
    "except Exception as e:\n"
    "    print('refused:', type(e).__name__, e)\n"
)
out = subprocess.run([sys.executable, "-c", probe, store], capture_output=True, text=True, timeout=60)
results["second_process_read_only_while_writer_open"] = (out.stdout + out.stderr).strip()[:200]
conn.close()

out = subprocess.run([sys.executable, "-c", probe, store], capture_output=True, text=True, timeout=60)
results["second_process_read_only_after_close"] = (out.stdout + out.stderr).strip()[:200]

for k, v in results.items():
    print(f"{k}: {v}")
shutil.rmtree(tmp, ignore_errors=True)
