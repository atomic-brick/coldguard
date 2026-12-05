"""Day-1 spike 3: which tools does Relate's read-only MCP server expose?"""
import json
import os
import shutil
import subprocess
import tempfile

import relate

tmp = tempfile.mkdtemp()
store = os.path.join(tmp, "s")
c = relate.connect(store)
c.execute("CREATE (:Unit {id:'u1'})")
c.commit()
c.close()

msgs = [
    {"jsonrpc": "2.0", "id": 1, "method": "initialize",
     "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                "clientInfo": {"name": "spike", "version": "0"}}},
    {"jsonrpc": "2.0", "method": "notifications/initialized"},
    {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
    {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
     "params": {"name": "write_cypher", "arguments": {"query": "CREATE (:X)"}}},
]
stdin = "".join(json.dumps(m) + "\n" for m in msgs)
p = subprocess.run([shutil.which("relate"), "serve", "--mcp", "stdio", "--read-only", "--database", store],
                   input=stdin, capture_output=True, text=True, timeout=60)
for line in p.stdout.splitlines():
    try:
        r = json.loads(line)
    except ValueError:
        continue
    if r.get("id") == 2:
        print("tools:", [t["name"] for t in r["result"]["tools"]])
    if r.get("id") == 3:
        print("write attempt:", json.dumps(r)[:200])
print("stderr:", p.stderr.strip()[:200])
shutil.rmtree(tmp, ignore_errors=True)
