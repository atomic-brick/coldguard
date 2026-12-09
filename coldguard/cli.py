"""ColdGuard command line.

  python -m coldguard demo [--serve] [--speed N]   graph + emulated fleet + the three scenes, one command
  python -m coldguard scene [NAME ...]             scenes end to end (attack ablation restock bypass lying approvals agent)
  python -m coldguard why U07 | EV-000001          why was it blocked? verdicts, evidence paths, approvals, audit hash
  python -m coldguard triage                        C8: rank sites by exposure x what sits behind them
  python -m coldguard update-gate FILE.json         C7: judge a vendor update before rollout
  python -m coldguard policy-check FILE.cypher      C11: does a new policy weaken any protection?
  python -m coldguard verify-audit [SCENE]          recompute a scene's audit chain from key_0
  python -m coldguard mcp-config                    MCP client config for read-only access to the graph
  python -m coldguard aggregate                     merge every scene store into one fleet view (U4)
  python -m coldguard web [--port 8000]             serve the browser demo (Relate in WebAssembly) locally
  python -m coldguard build-fleet                   rebuild data/fleet.rl, web/fleet_seed.cypher, data/devices.json
  python -m coldguard build-fleet --fleet F --out D  build and check your own fleet file (README: own fleet)
  python -m coldguard precheck                      check this machine can run everything
"""

from __future__ import annotations

import argparse
import os
import platform
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from importlib import metadata
from pathlib import Path

from coldguard import __version__, errors, graphio, store

CONTENTS_QUERY = """
MATCH (st:Store)-[:HAS_RACK]->(:Rack)-[:COOLS]->(u:Unit {id: $unit})-[:HOLDS]->(b:Batch)-[:OF]->(p:Product)
      -[:IN]->(c:Category)-[:REQUIRES]->(q:Requirement)-[:APPLIES_IN]->(j:Jurisdiction)<-[:IN_COUNTRY]-(st)
RETURN st.name AS site, j.name AS country, u.id AS unit, b.id AS batch, p.name AS product, b.qty AS qty, b.qty_unit AS qty_unit,
       b.value_eur AS value_eur, c.name AS category, q.id AS requirement, q.min_c AS min_c, q.max_c AS max_c,
       q.source AS source
"""


def _out(msg: str = "") -> None:
    print(msg, flush=True)


def _rel(p):
    """A path relative to the repo, or as it is if it lies outside (COLDGUARD_RUNTIME)."""
    try:
        return p.relative_to(store.ROOT)
    except ValueError:
        return p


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
    _out(f"[1/5] Graph   {_rel(store.LIVE)}  <- {_rel(store.SEED)}"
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
        _out(f"        -> {row['category']} -> {row['requirement']} {_range(row['min_c'], row['max_c'])}"
             f" (the rule in {row['country']}, where the site is)")
        _out(f"        source: {row['source']}")
        _out()
        conn.close()
        conn = None
        _out("[5/5] Scenes  every request goes over HTTP through the ColdGuard gateway to the emulated fleet")
        _scenes(SCENE_ORDER)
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


SCENE_ORDER = ["attack", "ablation", "restock", "bypass", "lying", "approvals", "demand-response", "guard-update", "failsafe"]
OPTIONAL_SCENES = ["openplc"]          # needs a local OpenPLC runtime (plc/README.md); not part of `demo`


def _scenes(names: list[str]) -> None:
    from coldguard.scenes import SCENES
    titles = {"attack": "Key scene: valid login, harmful setpoint",
              "ablation": "Ablation: the same attack without the contents edges",
              "restock": "Restock: same unit, same person, same command, different contents",
              "bypass": "Bypass: a change that never passes the gateway (watchdog)",
              "lying": "Lying controller: only the independent sensor tells the truth (watchdog)",
              "approvals": "Approvals and break-glass: independent authority paths",
              "demand-response": "optional, experimental: a scripted demand-response service raises setpoints within limits",
              "guard-update": "ColdGuard's own updates: dropped checks are held, a broken release rolls back",
              "failsafe": "Self-watchdog: the guard fails closed when it can't judge",
              "openplc": "OpenPLC tier: U07 on a real PLC runtime, through the gateway and around it"}
    for name in names:
        _out()
        _out(f"  == {titles[name]} ==")
        SCENES[name](out=_out)
    _out()


def cmd_scene(args) -> int:
    _ensure_artefacts()
    _scenes(args.names or SCENE_ORDER)
    _out("Ask why:  python -m coldguard why U07")
    return 0


# ---- why ------------------------------------------------------------------------------------------------
Q_WHY = """
MATCH (e:Evaluation)-[:OF]->(c:Change)
WHERE e.id = $key OR EXISTS { (c)-[:ON]->(:Unit {id: $key}) } OR EXISTS { (c)-[:ON]->(:Store {id: $key}) }
OPTIONAL MATCH (c)-[:BY]->(who)
OPTIONAL MATCH (c)-[:PART_OF]->(i:Incident)
OPTIONAL MATCH (a:Approval)-[:APPROVES]->(e)
RETURN e.id AS id, e.verdict AS verdict, e.headline AS headline, e.detail AS detail, e.at_iso AS at, e.seq AS seq,
       e.hash AS hash, c.op AS op, c.params AS params, c.source AS source, c.status AS status, who.id AS who,
       collect(DISTINCT i.id) AS incidents, collect(DISTINCT {by: a.by, reason: a.reason, path: a.path}) AS approvals
ORDER BY e.seq
"""


def _scene_stores() -> list[Path]:
    root = store.RUNTIME / "scenes"
    if not root.exists():
        return []
    return sorted((p for p in root.iterdir() if p.is_dir() and p.name in SCENE_ORDER + OPTIONAL_SCENES), key=lambda p: p.stat().st_mtime)


def cmd_why(args) -> int:
    import json
    stores = [Path(args.store)] if args.store else _scene_stores()
    if not stores:
        _out("No decisions recorded yet, so running the key scene first (about 5 s):")
        _ensure_artefacts()
        _scenes(["attack"])
        stores = _scene_stores()
    found = 0
    for path in stores:
        conn = graphio.connect(path, read_only=True)
        try:
            rows = conn.execute(Q_WHY, {"key": args.key}).fetchall()
        finally:
            conn.close()
        for r in rows:
            found += 1
            d = json.loads(r["detail"] or "{}")
            _out(f"[{path.name}] {r['id']}  {r['verdict']}  {r['at']}  {r['op']} {r['params']} by {r['who'] or r['source']}")
            _out(f"    {r['headline']}")
            for c in d.get("checks", []):
                mark = {"GREEN": "ok ", "RED": "RED", "AMBER": "AMB", "INFO": "   "}.get(c.get("outcome"), "   ")
                _out(f"    {mark} {c['id']:<4}{c.get('reason', '')}")
                for path_ in c.get("paths", [])[:2]:
                    _out(f"             {' -> '.join(map(str, path_))}")
            if d.get("allowed", {}).get("setpoint_c"):
                lo, hi = d["allowed"]["setpoint_c"]
                _out(f"    allowed setpoint today: {lo:g}..{hi:g}°C")
            for h in d.get("time_to_harm", []):
                if h.get("harm_min") is not None:
                    _out(f"    time to harm: {h['batch']} {h['product']} after {h['harm_min']:g} min "
                         f"(leaves its limits after {h['leaves_band_min']:g} min), EUR {h['value_eur']:,}")
            for f in d.get("findings", []):
                _out(f"    note {f['id']}: {f['reason']}: {' -> '.join(f['paths'][0])}")
            for a in r["approvals"]:
                if a.get("by"):
                    _out(f"    approved by {a['by']} via {' -> '.join(json.loads(a['path']))}: {a['reason']}")
            if r["incidents"]:
                _out(f"    incident: {', '.join(r['incidents'])}")
            if r["hash"]:
                _out(f"    audit: entry {r['seq']}, hash {r['hash'][:16]}…")
            _out()
    if not found:
        _out(f"No decisions about {args.key}.")
        return 1
    _out("The full record is in the graph: (:Evaluation)-[:OF]->(:Change)-[:ON]->(:Unit), (:Evaluation)-[:CITES]->(evidence).")
    return 0


# ---- fleet checks ---------------------------------------------------------------------------------------
def _fleet_conn():
    _ensure_artefacts()
    tmp = Path(tempfile.mkdtemp(prefix="coldguard-"))
    conn = graphio.connect(tmp / "s")
    graphio.load_seed(conn, store.SEED.read_text(encoding="utf-8"))
    return conn, tmp


def cmd_graph_value(args) -> int:
    import json
    from coldguard import graphvalue
    _out("What each relationship adds: the same change, judged with the whole graph and without one kind of")
    _out("knowledge (illustrations we wrote, not evaluation results; about 30 s)\n")
    rows = graphvalue.run()
    for r in rows:
        w, wo = r["with"], r["without"]
        _out(f"{r['check']}   {r['relationship']}")
        _out(f"   {r['story']}")
        _out(f"   {'with the whole graph:':<34}{w['verdict']:<6} {w['headline']}")
        if w["paths"]:
            _out(f"   {'':<34}path: {' -> '.join(map(str, w['paths'][0]))}")
        _out(f"   {r['without_what'] + ':':<34}{wo['verdict']:<6} {wo['headline']}\n")
    changed = sum(r["changed"] for r in rows)
    _out(f"{changed} of {len(rows)} verdicts change when their relationship is taken away.")
    if args.json:
        Path(args.json).write_text(json.dumps(rows, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        _out(f"Written to {args.json}")
    return 0 if changed == len(rows) else 1


def cmd_triage(args) -> int:
    from coldguard.fleetchecks import triage
    conn, tmp = _fleet_conn()
    try:
        _out("C8 exposure triage: what an attacker reaches through each supervisor\n")
        for i, r in enumerate(triage(conn), 1):
            _out(f"{i}. {r['supervisor']}  {r['name']}: {r['units']} units, EUR {r['value_eur'] or 0:,} of stock, "
                 f"criticality {r['criticality']} ({', '.join(r['categories'])})")
            _out(f"   exposure: {'; '.join(r['reasons']) or 'none found'}")
    finally:
        conn.close()
        shutil.rmtree(tmp, ignore_errors=True)
    return 0


def cmd_update_gate(args) -> int:
    import json
    from coldguard.fleetchecks import assess_update
    from coldguard.scenes import SCENE_TIME
    conn, tmp = _fleet_conn()
    try:
        update = json.loads(Path(args.file).read_text(encoding="utf-8"))
        for stage in update.pop("stages", None) or [update.get("stage")]:
            if isinstance(stage, dict):
                update.update(stage)
            r = assess_update(conn, update, at=SCENE_TIME)
            br = r["blast_radius"]
            _out(f"C7 {update['id']} stage {r['stage']}: {r['verdict']}  {r['headline']}")
            _out(f"   blast radius: {len(br['units'])} units at {', '.join(br['sites'])}, batches "
                 f"{', '.join(br['batches'])}, EUR {br['value_eur']:,}")
            for n in r["notes"]:
                _out(f"   note: {n}")
            for u in r["units"]:
                if u["verdict"] != "ALLOW":
                    _out(f"   {u['unit']} ({u['site']}): {u['verdict']}  {u['headline']}")
                    for p in u["paths"][:1]:
                        _out(f"      {' -> '.join(p)}")
    finally:
        conn.close()
        shutil.rmtree(tmp, ignore_errors=True)
    return errors.exit_code(errors.for_verdict(r["verdict"]))


def cmd_policy_check(args) -> int:
    from coldguard.fleetchecks import policy_check
    conn, tmp = _fleet_conn()
    try:
        r = policy_check(conn, Path(args.file).read_text(encoding="utf-8"))
        _out(f"C11 policy check: {r['verdict']}  {r['headline']}")
        _out(f"   compared: {', '.join(r['compared'])}")
        if r["unchanged"]:
            _out(f"   not in the file, so must be left as they are: {', '.join(r['unchanged'])}")
        for w in r["weakens"]:
            _out(f"   weakens:  {w}")
        for t in r["tightens"]:
            _out(f"   tightens: {t}")
    finally:
        conn.close()
        shutil.rmtree(tmp, ignore_errors=True)
    return errors.exit_code(errors.for_verdict(r["verdict"]))


def cmd_verify_audit(args) -> int:
    from coldguard import audit
    names = [args.scene] if args.scene else [p.name for p in _scene_stores()]
    if not names:
        _out("No scene stores yet: run  python -m coldguard scene")
        return 1
    bad = 0
    for name in names:
        adir = store.RUNTIME / "audit" / name
        k0 = audit.key0_path(adir)
        if not k0.exists():
            _out(f"  FAIL  {name:<10} no auditor key at {_rel(k0)} (stores made before Dec 9 evening kept it in the audit folder: "
                 f"run the scene again)")
            bad += 1
            continue
        conn = graphio.connect(store.RUNTIME / "scenes" / name, read_only=True)
        try:
            ok, msg = audit.verify(conn, bytes.fromhex(k0.read_text()), adir / "checkpoints.jsonl")
        finally:
            conn.close()
        _out(f"  {'PASS' if ok else 'FAIL'}  {name:<10} {msg}")
        bad += not ok
    return 1 if bad else 0


def cmd_web(args) -> int:
    import functools
    import http.server
    web = store.ROOT / "web"
    if not (web / "vendor" / "relate" / "relate_bg.wasm").exists():
        _out("web/vendor/relate is missing: run  npm ci --prefix web  then  python tools/build_web.py")
        return 1
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    handler = functools.partial(Quiet, directory=str(web))
    with http.server.ThreadingHTTPServer(("127.0.0.1", args.port), handler) as srv:
        _out(f"Browser demo: http://127.0.0.1:{args.port}/   (Ctrl+C to stop; ?recorded shows the recorded verdicts)")
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            pass
    return 0


def cmd_mcp_config(args) -> int:
    import json
    target = Path(args.store).resolve() if args.store else store.FLEET_RL
    exe = graphio.relate_cli() or "relate"
    _out(json.dumps({"mcpServers": {"coldguard": {
        "command": exe, "args": ["serve", "--mcp", "stdio", "--read-only", "--database", str(target)]}}}, indent=2))
    _out("\nRead-only: the server exposes only read_cypher and get_schema; writes are refused.", )
    if not graphio.relate_cli():
        _out("The Relate CLI isn't on PATH. Install it from https://relatedb.ai (optional; everything else works without it).")
    return 0


def cmd_aggregate(args) -> int:
    from coldguard.aggregate import aggregate
    stores = {p.name: p for p in _scene_stores()}
    if not stores:
        _out("No scene stores yet: run  python -m coldguard scene")
        return 1
    dest = store.RUNTIME / "fleet_aggregate"
    conn = store.fresh_live(dest)
    try:
        n = aggregate(stores, conn)
        rows = conn.execute("MATCH (e:Evaluation) RETURN e.source AS source, e.verdict AS verdict, count(*) AS n "
                            "ORDER BY source, verdict").fetchall()
    finally:
        conn.close()
    _out(f"Merged {len(stores)} stores into {_rel(dest)}: {n['nodes']} nodes, {n['relationships']} relationships")
    for r in rows:
        _out(f"   {r['source']:<10} {r['verdict']:<11} {r['n']}")
    return 0


# ---- evaluation ---------------------------------------------------------------------------------------
def cmd_eval(args) -> int:
    from coldguard.evaluation import main as ev
    _ensure_artefacts()
    if args.action == "seal":
        return ev.seal(_out)
    if args.action == "check-seal":
        return 0 if ev.check_seal(_out) else 1
    return ev.run_all(_out, args.sets, args.soak_weeks)


# ---- planted bugs -----------------------------------------------------------------------------------
def cmd_planted(args) -> int:
    from coldguard import planted
    _ensure_artefacts()
    _out("Planted-bug containment matrix: each flaw alone in H1's emulated supervisor or controllers,")
    _out("attacked with no ColdGuard, through the gateway, and around it (watchdog only).")
    rows = planted.matrix(_out, args.bugs or None)
    _out("")
    _out(planted.table(rows))
    if args.json:
        planted.save(rows, Path(args.json))
        _out("")
        _out(f"wrote {args.json}")
    return 0


# ---- build-fleet ------------------------------------------------------------------------------------
def cmd_build(args) -> int:
    from coldguard import fleet, onboard
    if args.fleet and not args.out:
        _out("give --out DIR for your own fleet: without it, build-fleet rewrites the demo's committed graph")
        return 2
    if args.fleet:
        fleet.load(Path(args.fleet).resolve())
    errors = onboard.validate(fleet.DATA, fleet.JURISDICTIONS, fleet.RULES)
    if errors:
        _out(f"{_rel(fleet.FLEET_FILE)}: {len(errors)} problem(s), nothing built:")
        for e in errors:
            _out(f"  - {e}")
        return 1
    if args.out:
        out = Path(args.out).resolve()
        paths = (out / "fleet.rl", out / "fleet_seed.cypher", out / "devices.json")
    else:
        paths = (store.FLEET_RL, store.SEED, store.DEVICES)
    counts = store.build(*paths)
    _out(f"built {', '.join(str(_rel(x)) for x in paths)} from {_rel(fleet.FLEET_FILE)}:"
         f" {counts['nodes']} nodes, {counts['rels']} relationships")
    conn = graphio.connect(paths[0], read_only=True)
    try:
        found = onboard.gaps(conn)
    finally:
        conn.close()
    _out(f"{len(found)} gap(s) ColdGuard reports but can't close itself:" if found else "no gaps found")
    for g in found:
        _out(f"  - {g}")
    return 0


# ---- reproduce ----------------------------------------------------------------------------------------
def cmd_reproduce(args) -> int:
    from coldguard import reproduce
    _ensure_artefacts()
    return reproduce.main(_out, quick=args.quick, full=args.full)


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
        missing = [str(_rel(p)) for p in (store.FLEET_RL, store.SEED, store.DEVICES) if not p.exists()]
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

    def subproc_read(path: Path) -> str:
        code = ("import relate, sys; c = relate.connect(sys.argv[1], read_only=True); "
                "print(c.execute('MATCH (n) RETURN count(n) AS n').fetchall()[0]['n'])")
        r = subprocess.run([sys.executable, "-c", code, str(path)], capture_output=True, text=True, timeout=60)
        return (r.stdout + r.stderr).strip()

    def dry_run():
        tmp = Path(tempfile.mkdtemp(prefix="coldguard-precheck-"))
        try:
            c = graphio.connect(tmp / "s")
            graphio.load_seed(c, store.SEED.read_text(encoding="utf-8"))
            c.autocommit = False
            c.execute("MATCH (u:Unit {id: 'U07'}) SET u.setpoint_c = 20.0")
            inside = c.execute("MATCH (u:Unit {id: 'U07'}) RETURN u.setpoint_c AS s").fetchall()[0]["s"]
            c.rollback()
            c.autocommit = True
            after = c.execute("MATCH (u:Unit {id: 'U07'}) RETURN u.setpoint_c AS s").fetchall()[0]["s"]
            path = c.execute("MATCH p = (:NetNode {id: 'Internet'})-[:ROUTES_TO]->+(:NetNode {id: 'SUP-S2'}) "
                             "WHERE none(n IN nodes(p) WHERE n.kind = 'gateway') "
                             "RETURN [n IN nodes(p) | n.id] AS p").fetchall()
            c.close()
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        if not (inside == 20.0 and after == 4.0):
            raise RuntimeError(f"saw {inside} inside, {after} after rollback")
        if not path:
            raise RuntimeError("quantified path pattern found no bypass")
        return "write seen inside the transaction (20°C), gone after rollback (4°C); -[:ROUTES_TO]->+ finds the S2 bypass"

    def concurrent_dir():
        tmp = Path(tempfile.mkdtemp(prefix="coldguard-precheck-"))
        try:
            w = graphio.connect(tmp / "live")
            w.execute("CREATE (:Probe {n: 1})")
            w.commit()
            out = subproc_read(tmp / "live")       # writer still holds the store
            w.close()
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        if out.splitlines()[-1:] != ["1"]:
            raise RuntimeError(f"second process could not read: {out[-200:]}")
        return "a second process reads the directory store while the writer holds it"

    def rl_lock():
        tmp = Path(tempfile.mkdtemp(prefix="coldguard-precheck-"))
        try:
            w = graphio.connect(tmp / "f.rl")
            w.execute("CREATE (:Probe {n: 1})")
            w.commit()
            out = subproc_read(tmp / "f.rl")
            w.close()
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        if "lock" in out.lower():
            return "a .rl file is locked against other openers while written (issue #1137), hence the directory store"
        raise RuntimeError(f"no lock seen: Relate's behaviour changed, revisit the design note ({out[-120:]})")

    def ro_hash():
        import hashlib
        before = hashlib.sha256(store.FLEET_RL.read_bytes()).hexdigest()
        out = subproc_read(store.FLEET_RL)
        after = hashlib.sha256(store.FLEET_RL.read_bytes()).hexdigest()
        if before != after:
            raise RuntimeError("read-only open changed data/fleet.rl")
        return f"read-only open of data/fleet.rl ({out.splitlines()[-1]} nodes) leaves it byte-identical"

    def mcp():
        exe = graphio.relate_cli()
        if not exe:
            raise FileNotFoundError("Relate CLI not on PATH (optional: the agent scene falls back to Python)")
        from coldguard.agent import McpClient
        m = McpClient(store.FLEET_RL, exe)
        try:
            n = m.read("MATCH (u:Unit) RETURN count(u) AS n")[0]["n"]
            try:
                m.tool("read_cypher", {"statement": "CREATE (:X)"})
                raise RuntimeError("the read-only MCP server accepted a write")
            except RuntimeError as e:
                if "accepted" in str(e):
                    raise
        finally:
            m.close()
        return f"tools {m.tools}; reads {n} units; a CREATE is refused"

    def audit_chains():
        from coldguard import audit
        stores = _scene_stores()
        if not stores:
            raise FileNotFoundError("no scene stores yet (run: python -m coldguard scene)")
        for p_ in stores:
            adir = store.RUNTIME / "audit" / p_.name
            c = graphio.connect(p_, read_only=True)
            try:
                ok, msg = audit.verify(c, bytes.fromhex(audit.key0_path(adir).read_text()), adir / "checkpoints.jsonl")
            finally:
                c.close()
            if not ok:
                raise RuntimeError(f"{p_.name}: {msg}")
        return f"{len(stores)} scene chains recomputed from key_0"

    check("Python >= 3.9", py)
    check("relate-db pinned version", relate_pkg)
    check("committed artefacts present", artefacts)
    check("fleet.rl == fleet_seed.cypher", round_trip)
    check("local ports", ports)
    check("relate CLI (optional)", relate_cli, required=False)
    check("Relate: dry run + path pattern", dry_run)
    check("Relate: directory store, 2 processes", concurrent_dir)
    check("Relate: .rl lock (issue #1137)", rl_lock)
    check("Relate: read-only leaves .rl intact", ro_hash)
    check("Relate: read-only MCP (optional)", mcp, required=False)
    check("audit chains (after scenes)", audit_chains, required=False)

    for status, name, detail in results:
        _out(f"  {status:<4}  {name:<38} {detail}")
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
    sc.add_argument("names", nargs="*", choices=SCENE_ORDER + OPTIONAL_SCENES)
    sc.set_defaults(fn=cmd_scene)
    w = sub.add_parser("why", help="explain the decisions about a unit, a site or an evaluation id")
    w.add_argument("key", help="a unit (U07), a site (H1) or an evaluation id (EV-000001)")
    w.add_argument("--store", help="a store directory (default: every scene store)")
    w.set_defaults(fn=cmd_why)
    gv = sub.add_parser("graph-value", help="what each relationship adds: each check's change, with and without it")
    gv.add_argument("--json", help="also write the results to this file")
    gv.set_defaults(fn=cmd_graph_value)
    sub.add_parser("triage", help="C8 exposure triage").set_defaults(fn=cmd_triage)
    ug = sub.add_parser("update-gate", help="C7: judge a vendor update")
    ug.add_argument("file")
    ug.set_defaults(fn=cmd_update_gate)
    pc = sub.add_parser("policy-check", help="C11: compare a proposed policy with the current one")
    pc.add_argument("file")
    pc.set_defaults(fn=cmd_policy_check)
    va = sub.add_parser("verify-audit", help="recompute audit chains from key_0")
    va.add_argument("scene", nargs="?")
    va.set_defaults(fn=cmd_verify_audit)
    mc = sub.add_parser("mcp-config", help="print an MCP client config for read-only graph access")
    mc.add_argument("--store")
    mc.set_defaults(fn=cmd_mcp_config)
    sub.add_parser("aggregate", help="merge scene stores into one fleet view").set_defaults(fn=cmd_aggregate)
    wb = sub.add_parser("web", help="serve the browser demo locally")
    wb.add_argument("--port", type=int, default=8000)
    wb.set_defaults(fn=cmd_web)
    ev = sub.add_parser("eval", help="the evaluation: seal the plan and predictions, check the seal, run it")
    ev.add_argument("action", choices=["seal", "check-seal", "run"])
    ev.add_argument("--sets", nargs="*", choices=["dev", "heldout", "adaptive", "generated"])
    ev.add_argument("--soak-weeks", type=int, default=4, help="0 to skip the soak")
    ev.set_defaults(fn=cmd_eval)
    pl = sub.add_parser("planted", help="planted-bug containment matrix (our own emulator only)")
    pl.add_argument("bugs", nargs="*", help="P01..P11 (default: all)")
    pl.add_argument("--json", help="also write the results as JSON")
    pl.set_defaults(fn=cmd_planted)
    b = sub.add_parser("build-fleet", help="build the graph from a fleet file (default: the demo fleet)")
    b.add_argument("--fleet", help="your fleet file (same shape as data/fleet/demo.json)")
    b.add_argument("--out", help="folder for the graph built from --fleet")
    b.set_defaults(fn=cmd_build)
    sub.add_parser("precheck", help="check this machine can run ColdGuard").set_defaults(fn=cmd_precheck)
    rp = sub.add_parser("reproduce", help="rerun the stated results and compare them with the committed ones")
    rp.add_argument("--quick", action="store_true", help="graph and decision grid only (about 1 min)")
    rp.add_argument("--full", action="store_true", help="also the 4-week soak")
    rp.set_defaults(fn=cmd_reproduce)
    args = ap.parse_args(argv)
    try:
        return args.fn(args)
    except (BrokenPipeError, OSError) as e:      # output piped into `head` and closed early
        if isinstance(e, BrokenPipeError) or getattr(e, "errno", None) == 22:
            try:
                sys.stdout = open(os.devnull, "w")
            except OSError:
                pass
            return 0
        raise
