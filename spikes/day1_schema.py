"""Day-1 spike 4: load schema + policy seed into a fresh store; check counts and constraints."""
import os
import shutil
import tempfile

import relate

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def statements(path):
    text = "\n".join(l for l in open(path, encoding="utf-8").read().splitlines()
                     if not l.strip().startswith("//"))
    return [s.strip() for s in text.split(";") if s.strip()]


tmp = tempfile.mkdtemp()
c = relate.connect(os.path.join(tmp, "s"))
for f in ("schema.cypher", "policy_seed.cypher"):
    for st in statements(os.path.join(ROOT, "coldguard", f)):
        c.execute(st)
    c.commit()

print(c.execute("MATCH (n) RETURN labels(n)[0] AS label, count(*) AS n ORDER BY label").fetchall())
print(c.execute("MATCH ()-[r]->() RETURN type(r) AS t, count(*) AS n").fetchall())
try:
    c.execute("CREATE (:Operation {name:'set_setpoint'})")
    c.commit()
    print("constraint NOT enforced")
except Exception as e:
    print("constraint enforced:", type(e).__name__)
    c.rollback()
c.close()
shutil.rmtree(tmp, ignore_errors=True)
