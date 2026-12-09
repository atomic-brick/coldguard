"""A scripted automation client, and the read-only MCP channel it reads the graph through.

No language model and no API key: the client is deterministic so anyone can run it. The demand-response scene
(optional, experimental) uses it as an automated service that may raise case setpoints:

  - it reads only a limits-only store (units, batches, products, limits) through
    `relate serve --mcp stdio --read-only` (only `read_cypher` and `get_schema` exist there, so it cannot change
    the graph, and the store holds no people, roles or network routes);
  - it acts only through the gateway, as an `Agent` node whose authority is a path through the human who
    delegated it (`(:Agent)-[:ACTS_FOR {until, ops}]->(:Person)`);
  - when it asks for too much it gets a verdict with the allowed range and can back off.

If the Relate CLI isn't installed, it falls back to a read-only Python connection to the same directory store
and says so.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

from coldguard import graphio
from coldguard.sim.emulator import call

# Read from the limits-only store, which scenes.SITE_LIMITS builds with only the rules that apply in the site's
# country, so this query needs no country of its own (that store has no Store or Jurisdiction nodes).
LIMITS = """
MATCH (u:Unit {id: $unit})-[:HOLDS]->(b:Batch)-[:OF]->(:Product)-[:IN]->(:Category)-[:REQUIRES]->(q:Requirement)
RETURN b.id AS batch, q.id AS requirement, q.min_c AS min_c, q.max_c AS max_c ORDER BY batch
"""


class McpClient:
    """Minimal JSON-RPC over stdio to `relate serve --mcp stdio --read-only`."""

    def __init__(self, store: Path, exe: str):
        self.proc = subprocess.Popen([exe, "serve", "--mcp", "stdio", "--read-only", "--database", str(store)],
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                     text=True, encoding="utf-8")
        self._id = 0
        self._rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                 "clientInfo": {"name": "coldguard-agent", "version": "0.1"}})
        self._send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        self.tools = [t["name"] for t in self._rpc("tools/list", {})["tools"]]

    def _send(self, msg: dict) -> None:
        self.proc.stdin.write(json.dumps(msg) + "\n")
        self.proc.stdin.flush()

    def _rpc(self, method: str, params: dict) -> dict:
        self._id += 1
        self._send({"jsonrpc": "2.0", "id": self._id, "method": method, "params": params})
        while True:
            line = self.proc.stdout.readline()
            if not line:
                raise ConnectionError("MCP server closed")
            msg = json.loads(line)
            if msg.get("id") == self._id:
                if "error" in msg:
                    raise RuntimeError(msg["error"])
                return msg["result"]

    def tool(self, name: str, arguments: dict) -> dict:
        r = self._rpc("tools/call", {"name": name, "arguments": arguments})
        text = r["content"][0]["text"]
        if r.get("isError"):
            raise RuntimeError(text)
        return json.loads(text)

    def read(self, statement: str, parameters: dict | None = None) -> list[dict]:
        return self.tool("read_cypher", {"statement": statement, "parameters": parameters or {}})["rows"]

    def close(self) -> None:
        try:
            self.proc.stdin.close()
            self.proc.wait(timeout=10)
        except Exception:
            self.proc.kill()


class ScriptedAgent:
    def __init__(self, agent_id: str, secret: str, gateway_url: str, store: Path):
        self.id, self.url = agent_id, gateway_url
        exe = graphio.relate_cli()
        if exe:
            self.mcp, self.conn = McpClient(store, exe), None
            self.channel = "read-only MCP (relate serve --mcp stdio --read-only)"
        else:
            self.mcp, self.conn = None, graphio.connect(store, read_only=True)
            self.channel = "a read-only Relate connection (Relate CLI not installed, so no MCP)"
        status, body = call("POST", gateway_url + "/api/login", {"user": agent_id, "password": secret})
        if status != 200:
            raise PermissionError(body)
        self.token = body["token"]

    def read(self, statement: str, parameters: dict | None = None) -> list[dict]:
        if self.mcp:
            return self.mcp.read(statement, parameters)
        return self.conn.execute(statement, parameters or {}).fetchall()

    def limits(self, unit: str) -> list[dict]:
        return self.read(LIMITS, {"unit": unit})

    def post(self, path: str, body: dict):
        return call("POST", self.url + path, body, self.token)

    def set_setpoint(self, unit: str, value: float):
        return self.post(f"/api/units/{unit}/params", {"setpoint_c": value})

    def close(self) -> None:
        if self.mcp:
            self.mcp.close()
        if self.conn:
            self.conn.close()
