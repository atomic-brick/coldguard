"""ColdGuard command line.

  python -m coldguard demo [--serve] [--speed N]   graph + emulated fleet + the three scenes, one command
  python -m coldguard scene attack|restock|ablation one scene, end to end through the gateway
  python -m coldguard build-fleet                   rebuild data/fleet.rl, web/fleet_seed.cypher, data/devices.json
  python -m coldguard precheck                      check this machine can run everything
"""

from __future__ import annotations

import argparse
import platform
import shutil
import socket
import sys
import tempfile
import time
from importlib import metadata
from pathlib import Path

from coldguard import __version__, graphio, store

CONTENTS_QUERY = """
MATCH (st:Store)-[:HAS_RACK]->(:Rack)-[:COOLS]->(u:Unit {id: $unit})-[:HOLDS]->(b:Batch)-[:OF]->(p:Product)
      -[:IN]->(c:Category)-[:REQUIRES]->(q:Requirement)
RETURN st.name AS site, u.id AS unit, b.id AS batch, p.name AS product, b.qty AS qty, b.qty_unit AS qty_unit,
       b.value_eur AS value_eur, c.name AS category, q.id AS requirement, q.min_c AS min_c, q.max_c AS max_c,
       q.source AS source
"""


def _out(msg: str = "") -> None:
    print(msg, flush=True)


def _counts(conn) -> tuple[int, int]:
    n = conn.execute("MATCH (n) RETURN count(n) AS c").fetchall()[0]["c"]
    r = conn.execute("MATCH ()-[r]->() RETURN count(r) AS c").fetchall()[0]["c"]
    return n, r


def _ensure_artefacts() -> None:
    if not (store.SEED.exists() and store.DEVICES.exists()):
        _out("  artefacts missing, building them from coldguard/fleet.py ...")
        store.build()


def _range(min_c, max_c) -> str:
    if min_c is None:
        return f"<= {max_c:g}°C"
    if max_c is None:
        return f">= {min_c:g}°C"
    return f"{min_c:g}–{max_c:g}°C"


# ---- demo ---------------------------------------------------------------------------------------------
def cmd_demo(args) -> int:
    from coldguard.protocols.modbus import ModbusClient
    from coldguard.protocols.registers import BY_NAME, decode
    from coldguard.sim.controller import STATES
    from coldguard.sim.emulator import Fleet, call

    _out(f"ColdGuard {__version__} demo   (relate-db {metadata.version('relate-db')}, Python {platform.python_version()})")
    _out()
    _ensure_artefacts()
    conn = store.fresh_live()
    nodes, rels = _counts(conn)
    _out(f"[1/5] Graph   {store.LIVE.relative_to(store.ROOT)}  <- {store.SEED.relative_to(store.ROOT)}"
         f"   {nodes} nodes, {rels} relationships")

    fleet = Fleet(store.devices(), speed=args.speed).start()
    try:
        n_units = sum(len(s.units) for s in fleet.sites.values())
        _out(f"[2/5] Fleet   {len(fleet.sites)} sites, {n_units} emulated case controllers, clock x{args.speed:g}")
        for sid, s in fleet.sites.items():
            u = s.urls
            _out(f"        {sid:<3} supervisor {u['supervisor']:<24} modbus {u['modbus']:<17} sensors {u['sensors']}")

        h1 = fleet.sites["H1"]
        host, port = h1.urls["modbus"].split(":")
        m = ModbusClient(host, int(port))
        try:
            sp = decode(BY_NAME["setpoint_c"], m.read_holding(1, 0, 1)[0])
            air, state = m.read_holding(1, 100, 2)
        finally:
            m.close()
        _out(f"[3/5] Device  H1 unit 1 over Modbus: setpoint {sp:g}°C, air {decode(BY_NAME['reported_air_c'], air):.1f}°C,"
             f" {STATES[state]}.  That is all the controller knows.")
        status, info = call("GET", h1.urls["supervisor"] + "/api/info")
        _out(f"        supervisor banner: {info['model']}, firmware {info['firmware']} (HTTP {status})")

        row = conn.execute(CONTENTS_QUERY, {"unit": "U07"}).fetchall()[0]
        _out(f"[4/5] Graph   only Relate knows what unit 1 protects:")
        _out(f"        {row['site']} / {row['unit']} holds {row['batch']} {row['product']}"
             f" ({row['qty']} {row['qty_unit']}, EUR {row['value_eur']:,})")
        _out(f"        -> {row['category']} -> {row['requirement']} {_range(row['min_c'], row['max_c'])}")
        _out(f"        source: {row['source']}")
        _out()
        conn.close()
        conn = None
        _out("[5/5] Scenes  every request goes over HTTP through the ColdGuard gateway to the emulated fleet")
        _scenes(["attack", "ablation", "restock"])
        if args.serve:
            _out("Serving. Ctrl+C to stop.")
            try:
                while True:
                    time.sleep(1)
            except KeyboardInterrupt:
                pass
        else:
            _out("Demo OK. Run with --serve to keep the fleet running.")
    finally:
        fleet.stop()
        if conn is not None:
            conn.close()
    return 0


def _scenes(names: list[str]) -> None:
    from coldguard.scenes import SCENES
    titles = {"attack": "Key scene: valid login, harmful setpoint",
              "ablation": "Ablation: the same attack without the contents edges",
              "restock": "Restock: same unit, same person, same command, different contents"}
    for name in names:
        _out()
        _out(f"  == {titles[name]} ==")
        SCENES[name](out=_out)
    _out()


def cmd_scene(args) -> int:
    _ensure_artefacts()
    _scenes(args.names or ["attack", "ablation", "restock"])
    return 0


# ---- build-fleet ------------------------------------------------------------------------------------
def cmd_build(args) -> int:
    counts = store.build()
    _out(f"built {store.FLEET_RL.relative_to(store.ROOT)}, {store.SEED.relative_to(store.ROOT)},"
         f" {store.DEVICES.relative_to(store.ROOT)}: {counts['nodes']} nodes, {counts['rels']} relationships")
    return 0


# ---- precheck -----------------------------------------------------------------------------------------
def cmd_precheck(args) -> int:
    results: list[tuple[str, str, str]] = []

    def check(name: str, fn, required: bool = True):
        try:
            detail = fn() or ""
            results.append(("PASS", name, detail))
        except Exception as e:  # report, never crash
            results.append(("FAIL" if required else "INFO", name, f"{type(e).__name__}: {e}"))

    def py():
        if sys.version_info < (3, 9):
            raise RuntimeError(f"Python {platform.python_version()} < 3.9")
        return platform.python_version()

    def relate_pkg():
        v = metadata.version("relate-db")
        if v != "1.5.0":
            raise RuntimeError(f"relate-db {v}, pinned 1.5.0")
        return v

    def artefacts():
        missing = [str(p.relative_to(store.ROOT)) for p in (store.FLEET_RL, store.SEED, store.DEVICES) if not p.exists()]
        if missing:
            raise FileNotFoundError(", ".join(missing) + " (run: python -m coldguard build-fleet)")
        return "fleet.rl, fleet_seed.cypher, devices.json"

    def round_trip():
        tmp = Path(tempfile.mkdtemp(prefix="coldguard-precheck-"))
        try:
            shutil.copy(store.FLEET_RL, tmp / "fleet.rl")
            a = graphio.connect(tmp / "fleet.rl", read_only=True)
            snap = _counts(a)
            a.close()
            b = graphio.connect(tmp / "seed_store")
            graphio.load_seed(b, store.SEED.read_text(encoding="utf-8"))
            seeded = _counts(b)
            b.close()
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        if snap != seeded:
            raise RuntimeError(f"fleet.rl {snap} != seed {seeded}")
        return f"{snap[0]} nodes, {snap[1]} relationships in both"

    def ports():
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            return f"loopback port {s.getsockname()[1]} bindable"

    def relate_cli():
        exe = graphio.relate_cli()
        if not exe:
            raise FileNotFoundError("relate CLI not on PATH (optional: only for MCP/clone extras)")
        return exe

    check("Python >= 3.9", py)
    check("relate-db pinned version", relate_pkg)
    check("committed artefacts present", artefacts)
    check("fleet.rl == fleet_seed.cypher", round_trip)
    check("local ports", ports)
    check("relate CLI (optional)", relate_cli, required=False)

    for status, name, detail in results:
        _out(f"  {status:<4}  {name:<32} {detail}")
    failed = sum(1 for s, _, _ in results if s == "FAIL")
    _out(f"\n{'precheck OK' if not failed else f'{failed} check(s) failed'}")
    return 1 if failed else 0


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:  # pipes and CI logs get UTF-8 (°, –, § in sources); real consoles already handle Unicode
            if stream.isatty():
                stream.reconfigure(errors="replace")
            else:
                stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(prog="coldguard", description="Contents-aware guardrail for legacy refrigeration")
    ap.add_argument("--version", action="version", version=__version__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("demo", help="build the graph, start the emulated fleet, show both views")
    d.add_argument("--serve", action="store_true", help="keep running until Ctrl+C")
    d.add_argument("--speed", type=float, default=60.0, help="simulated seconds per real second (default 60)")
    d.set_defaults(fn=cmd_demo)
    sc = sub.add_parser("scene", help="run demo scenes end to end through the gateway")
    sc.add_argument("names", nargs="*", choices=["attack", "ablation", "restock"])
    sc.set_defaults(fn=cmd_scene)
    sub.add_parser("build-fleet", help="rebuild the committed graph artefacts").set_defaults(fn=cmd_build)
    sub.add_parser("precheck", help="check this machine can run ColdGuard").set_defaults(fn=cmd_precheck)
    args = ap.parse_args(argv)
    return args.fn(args)
