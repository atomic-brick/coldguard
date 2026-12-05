"""Where the graph lives.

  data/fleet.rl          committed snapshot (single file; open read-only or as a temp copy)
  web/fleet_seed.cypher  the same graph as a Cypher script (WASM demo, CLI-free rebuilds)
  data/devices.json      what the emulated controllers know (no contents, no people)
  runtime/fleet_live/    the directory store the single writer process uses (gitignored)

Relate locks a .rl file against every other opener while a writer holds it (issue #1137), and
`--read-only=live` only follows directory stores. So the writer uses a directory store and the
committed artefact is a snapshot.
"""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

from coldguard import fleet, graphio

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
WEB = ROOT / "web"
RUNTIME = Path(os.environ["COLDGUARD_RUNTIME"]) if os.environ.get("COLDGUARD_RUNTIME") else ROOT / "runtime"
FLEET_RL = DATA / "fleet.rl"
SEED = WEB / "fleet_seed.cypher"
DEVICES = DATA / "devices.json"
LIVE = RUNTIME / "fleet_live"


def build(out_rl: Path = FLEET_RL, seed_path: Path = SEED, devices_path: Path = DEVICES) -> dict:
    """Build the committed artefacts from the fleet definition. Deterministic."""
    for p in (out_rl, seed_path, devices_path):
        p.parent.mkdir(parents=True, exist_ok=True)
    if out_rl.exists():
        out_rl.unlink()
    conn = graphio.connect(out_rl)
    graphio.apply_schema(conn)
    fleet.load_into(conn)
    seed = graphio.export_seed(conn)
    counts = conn.execute("MATCH (n) RETURN count(n) AS nodes").fetchall()[0]
    counts.update(conn.execute("MATCH ()-[r]->() RETURN count(r) AS rels").fetchall()[0])
    conn.close()
    seed_path.write_text(seed, encoding="utf-8")
    devices_path.write_text(json.dumps(fleet.devices(), indent=2), encoding="utf-8")
    return counts


def fresh_live(live: Path = LIVE, seed_path: Path = SEED):
    """Create a fresh runtime directory store from the seed script and return a writable connection."""
    if live.exists():
        shutil.rmtree(live)
    live.parent.mkdir(parents=True, exist_ok=True)
    conn = graphio.connect(live)
    graphio.load_seed(conn, seed_path.read_text(encoding="utf-8"))
    return conn


def devices(devices_path: Path = DEVICES) -> dict:
    return json.loads(devices_path.read_text(encoding="utf-8"))
