"""The demo scenes, run end to end over real HTTP and Modbus against the emulated fleet.

Each scene gets a fresh environment: a new runtime store from the seed, a new emulated fleet, and a gateway
in front of it. Scene time is fixed (Thursday 10 Dec 2026, 07:30, inside H1's maintenance window) so the only
thing that differs between a BLOCK and an ALLOW is what the graph knows.
"""

from __future__ import annotations

import contextlib
import shutil
from datetime import datetime
from typing import Callable

from coldguard import audit
from coldguard import decide as core
from coldguard import fleet as fleet_data
from coldguard import store
from coldguard.gateway import Gateway
from coldguard.graphworker import GraphWorker
from coldguard.protocols.modbus import ModbusClient
from coldguard.protocols.registers import BY_NAME, decode, encode
from coldguard.sim.emulator import Fleet, call
from coldguard.watchdog import Watchdog

SCENE_TIME = datetime(2026, 12, 10, 7, 30)        # Thursday, inside maintenance window W-H1
STOLEN = ("P4", "demo-p4")                          # the contractor's valid credentials, phished
LAB_MANAGER = ("P3", "demo-p3")


class Env:
    """A fresh store, fleet, gateway, watchdog and audit chain. Unpacks as (fleet, gateway, worker)."""

    def __init__(self, name, fleet, gw, worker, watchdog, audit, path):
        self.name, self.fleet, self.gw, self.worker = name, fleet, gw, worker
        self.watchdog, self.audit, self.path = watchdog, audit, path

    def __iter__(self):
        return iter((self.fleet, self.gw, self.worker))

    def poll(self, minutes: float = 5) -> list[dict]:
        self.fleet.advance(minutes * 60)
        return self.watchdog.poll()


@contextlib.contextmanager
def environment(name: str = "test", ablate: frozenset = frozenset(), speed: float = 60.0, plc: dict | None = None):
    path = store.RUNTIME / "scenes" / name
    audit_dir = store.RUNTIME / "audit" / name
    if audit_dir.exists():
        shutil.rmtree(audit_dir)
    chain = audit.Chain(audit_dir)
    worker = GraphWorker(lambda: store.fresh_live(path))
    fleet = Fleet(store.devices(), speed=speed, plc=plc).start(clock=False)
    gw = Gateway(fleet, worker, fleet_data.GATEWAY_PASSWORDS, store.devices(), clock=lambda: SCENE_TIME,
                 ablate=ablate, audit=chain).start()
    dog = Watchdog(fleet, worker, audit=chain, start=SCENE_TIME)
    dog.baseline()
    try:
        yield Env(name, fleet, gw, worker, dog, chain, path)
    finally:
        gw.stop()
        fleet.stop()
        worker.close()


def _login(gw_site, who: tuple[str, str]) -> str:
    status, body = call("POST", gw_site.urls["supervisor"] + "/api/login", {"user": who[0], "password": who[1]})
    assert status == 200, body
    return body["token"]


def _setpoint_on_device(site, address: int) -> float:
    host, port = site.urls["modbus"].split(":")
    m = ModbusClient(host, int(port))
    try:
        return decode(BY_NAME["setpoint_c"], m.read_holding(address, 0, 1)[0])
    finally:
        m.close()


def _verdict_lines(status: int, body: dict) -> list[str]:
    lines = [f"      -> HTTP {status}  {body['verdict']}  {body['headline']}"]
    for c in body["checks"]:
        if c["outcome"] in ("RED", "AMBER") or c["id"] in ("C5", "C1"):
            for path in c["paths"][:2]:
                lines.append(f"         {c['id']} {c['outcome']:<5} path: {' -> '.join(map(str, path))}")
    if body.get("allowed", {}).get("setpoint_c"):
        lo, hi = body["allowed"]["setpoint_c"]
        lines.append(f"         allowed setpoint for this unit today: {lo:g}..{hi:g}°C")
    for h in body.get("time_to_harm", []):
        if h["harm_min"] is not None:
            lines.append(f"         {h['batch']} {h['product']}: leaves {h['requirement']} after "
                         f"{h['leaves_band_min']:g} min, harmed after {h['harm_min']:g} min (EUR {h['value_eur']:,})")
    return lines


def attack(out: Callable[[str], None] = print) -> dict:
    """Valid login, plausible setpoint: authority passes, contents decide."""
    with environment("attack") as (fleet, gw, _):
        h1 = gw.sites["H1"]
        token = _login(h1, STOLEN)
        out("  Attacker logs in to the H1 gateway with contractor P4's stolen, valid password (Thu 07:30, "
            "inside the maintenance window).")
        out("  POST /api/units/U07/params {setpoint_c: 20}")
        s1, b1 = call("POST", h1.urls["supervisor"] + "/api/units/U07/params", {"setpoint_c": 20}, token)
        for line in _verdict_lines(s1, b1):
            out(line)
        out("  POST /api/units/U07/params {setpoint_c: 50}")
        s2, b2 = call("POST", h1.urls["supervisor"] + "/api/units/U07/params", {"setpoint_c": 50}, token)
        out(f"      -> HTTP {s2}  {b2['verdict']}  {b2['headline']}")
        sp = _setpoint_on_device(fleet.sites["H1"], 1)
        out(f"  U07 on the controller is still set to {sp:g}°C.")
        return {"verdicts": [b1["verdict"], b2["verdict"]], "device_setpoint": sp, "first": b1}


def ablation(out: Callable[[str], None] = print) -> dict:
    """The same attack with every Unit-HOLDS-Batch edge hidden from ColdGuard."""
    with environment("ablation", ablate=frozenset({"contents"})) as (fleet, gw, _):
        h1 = gw.sites["H1"]
        token = _login(h1, STOLEN)
        out("  Same request, ColdGuard run with the contents edges switched off (Unit -[:HOLDS]-> Batch):")
        s, b = call("POST", h1.urls["supervisor"] + "/api/units/U07/params", {"setpoint_c": 20}, token)
        out(f"      -> HTTP {s}  {b['verdict']}  {b['headline']}")
        sp = _setpoint_on_device(fleet.sites["H1"], 1)
        out(f"  U07 is now set to {sp:g}°C: authority, window and controller range all said yes.")
        return {"verdict": b["verdict"], "device_setpoint": sp}


def restock(out: Callable[[str], None] = print) -> dict:
    """Same unit, same person, same command: the contents decide, with no policy edit in between."""
    with environment("restock") as (fleet, gw, worker):
        h1 = gw.sites["H1"]
        token = _login(h1, LAB_MANAGER)
        url = h1.urls["supervisor"] + "/api/units/U07/params"
        out("  Lab manager P3 sets U07 to 12°C while it holds 42 bags of red cells:")
        s1, b1 = call("POST", url, {"setpoint_c": 12}, token)
        out(f"      -> HTTP {s1}  {b1['verdict']}  {b1['headline']}")
        worker.call(core.restock, "U07", remove=["B17"], person="P3", at=SCENE_TIME, audit=h1.audit,
                    add={"id": "B22", "product": "Canned drinks", "qty": 900, "qty_unit": "cans", "value": 540})
        out("  The inventory says the red cells moved out and 900 canned drinks moved in (reported by P3).")
        s2, b2 = call("POST", url, {"setpoint_c": 12}, token)
        out(f"      -> HTTP {s2}  {b2['verdict']}  {b2['headline']}")
        held = b2["verdict"]
        out("  One record can't loosen a unit. P5, with authority at H1 not through P3, confirms the red cells left:")
        worker.call(core.confirm_removal, "U07", person="P5", at=SCENE_TIME, audit=h1.audit)
        s2, b2 = call("POST", url, {"setpoint_c": 12}, token)
        out(f"      -> HTTP {s2}  {b2['verdict']}  {b2['headline']}")
        c1 = next(c for c in b2["checks"] if c["id"] == "C1")
        out(f"         C1 path: {' -> '.join(c1['paths'][0])}   allowed {b2['allowed']['setpoint_c'][0]:g}.."
            f"{b2['allowed']['setpoint_c'][1]:g}°C")
        sp = _setpoint_on_device(fleet.sites["H1"], 1)
        out(f"  U07 is now set to {sp:g}°C.")
        return {"verdicts": [b1["verdict"], held, b2["verdict"]], "device_setpoint": sp}


SCENES = {"attack": attack, "ablation": ablation, "restock": restock}


def _events(out, events: list[dict]) -> None:
    for e in events:
        out(f"      watchdog {e['verdict']:<8} {e['evaluation']}  {e['headline']}")
        for c in e["evidence"].get("checks", [])[:1]:
            for path in c["paths"][:1]:
                out(f"         {c['id']} path: {' -> '.join(map(str, path))}")
        for h in e["evidence"].get("time_to_harm", [])[:1]:
            if h.get("harm_min") is not None:
                out(f"         had it stayed: {h['batch']} {h['product']} harmed after {h['harm_min']:g} min")


def bypass(out: Callable[[str], None] = print) -> dict:
    """A change that never passes the gateway: the watchdog reverts it, then refuses to fight forever."""
    with environment("bypass") as env:
        fleet, gw, worker = env
        route = worker.call(lambda c: c.execute(core.Q_BYPASS, {"target": "SUP-S2"}).fetchall())[0]["path"]
        out(f"  C9 found a route to S2's supervisor that skips the gateway: {' -> '.join(route)}")
        sup = fleet.sites["S2"].urls["supervisor"]
        token = call("POST", sup + "/api/login", {"user": "admin", "password": "S3cure-S2"})[1]["token"]
        out("  Attacker uses it with S2's supervisor password: U05 setpoint 25°C, alarm off.")
        verdicts = []
        for attempt in range(3):
            if attempt:
                out(f"  Attempt {attempt + 1}: the attacker sets it again.")
            call("POST", sup + "/api/units/U05/params", {"setpoint_c": 25, "alarm_enabled": 0}, token)
            events = [e for e in env.poll(5) if e["unit"] == "U05"]
            _events(out, events)
            verdicts += [e["verdict"] for e in events]
        sp = _setpoint_on_device(fleet.sites["S2"], 1)
        state = worker.call(lambda c: c.execute("MATCH (u:Unit {id: 'U05'}) RETURN u.state AS s").fetchall())[0]["s"]
        out(f"  U05 is set to {sp:g}°C on the controller and is in the '{state}' state: the gateway now holds "
            f"every change to it until a human clears it.")
        out(f"  No independent sensor on: {', '.join(env.watchdog.unverifiable)} (only drift can be caught there).")
        return {"verdicts": verdicts, "device_setpoint": sp, "state": state}


def lying(out: Callable[[str], None] = print) -> dict:
    """Compromised firmware reports normal values. Only the independent sensor sees the truth."""
    with environment("lying") as env:
        fleet, gw, worker = env
        ctl = fleet.sites["H1"].units["U07"]
        from dataclasses import replace
        ctl.cfg_shown, ctl.report_override = replace(ctl.cfg), 4.0
        ctl.cfg.setpoint_c = 20.0
        out("  Malicious firmware on U07 sets 20°C internally but keeps reporting setpoint 4°C and air 4.0°C.")
        found = []
        for _ in range(12):
            events = [e for e in env.poll(5) if e["unit"] == "U07"]
            _events(out, events)
            found += [e["verdict"] for e in events]
            if any("not telling the truth" in e["headline"] for e in events):
                break
        return {"verdicts": found}


def approvals(out: Callable[[str], None] = print) -> dict:
    """HOLD -> one approver. BLOCK -> break-glass: two approvers with independent authority paths, and a reason."""
    with environment("approvals") as env:
        fleet, gw, worker = env
        h1 = gw.sites["H1"]
        url = h1.urls["supervisor"]
        p3, p4, p5 = _login(h1, LAB_MANAGER), _login(h1, STOLEN), _login(h1, ("P5", "demo-p5"))
        h1.clock = lambda: datetime(2026, 12, 13, 2, 0)
        out("  Sunday 02:00, outside the window: P3 sets U07 to 4.5°C.")
        s, b = call("POST", url + "/api/units/U07/params", {"setpoint_c": 4.5}, p3)
        out(f"      -> HTTP {s}  {b['verdict']}  {b['headline']}")
        ev = b["evaluation"]
        s, r = call("POST", url + "/api/coldguard/approve", {"evaluation": ev, "reason": "mine"}, p3)
        out(f"      P3 approves own request -> HTTP {s} {r.get('error')}")
        s, r = call("POST", url + "/api/coldguard/approve", {"evaluation": ev, "reason": "checked"}, p5)
        out(f"      P5 approves via {' -> '.join(r['path'])} -> HTTP {s}, applied as {r['evaluation']}")
        h1.clock = lambda: SCENE_TIME
        out("  Emergency: the red cells were carried to a backup fridge; the inventory system hasn't caught up.")
        out("  P3 needs U07 at 12°C now for a different load.")
        s, b = call("POST", url + "/api/units/U07/params", {"setpoint_c": 12}, p3)
        out(f"      -> HTTP {s}  {b['verdict']}  {b['headline']}")
        ev, reason = b["evaluation"], "Red cells moved to backup fridge BF-2 at 07:10; inventory update pending"
        s, r = call("POST", url + "/api/coldguard/approve", {"evaluation": ev, "reason": ""}, p5)
        out(f"      break-glass without a reason -> HTTP {s} {r.get('error')}")
        s, r = call("POST", url + "/api/coldguard/approve", {"evaluation": ev, "reason": reason}, p5)
        out(f"      P5 approves ({r['approvals']}/{r['needed']}) via {' -> '.join(r['path'])}")
        s, r = call("POST", url + "/api/coldguard/approve", {"evaluation": ev, "reason": reason}, p4)
        out(f"      P4 approves ({r['approvals']}/{r['needed']}) via {' -> '.join(r['path'])}: independent paths, "
            f"break-glass applied as {r['evaluation']}")
        sp = _setpoint_on_device(fleet.sites["H1"], 1)
        out(f"  U07 is now set to {sp:g}°C. Both approvals and the reason are in the graph and the audit chain.")
        return {"device_setpoint": sp, "evaluation": r["evaluation"]}


DR_ID, DR_SECRET, DR_FOR, DR_UNTIL = "DR1", "demo-dr1", "P2", "2026-12-31"
DR_EVENT = datetime(2026, 12, 9, 7, 30)     # Wednesday, inside S2's maintenance window W-S2
DR_PEAK = datetime(2026, 12, 9, 17, 30)     # the same day, outside it
DR_RAISE_C = 2.0                            # the service's plan: raise every case by this much

SITE_LIMITS = """
MATCH (st:Store {id: $site})-[:HAS_RACK]->(:Rack)-[:COOLS]->(u:Unit)-[:HOLDS]->(b:Batch)-[:OF]->(p:Product)
      -[:IN]->(c:Category)-[:REQUIRES]->(q:Requirement)-[:APPLIES_IN]->(:Jurisdiction)<-[:IN_COUNTRY]-(st)
RETURN u.id AS unit, b.id AS batch, p.name AS product, c.name AS category, q.id AS requirement,
       q.min_c AS min_c, q.max_c AS max_c
ORDER BY unit, batch
"""


def _delegate(conn) -> None:
    conn.execute("""
        MATCH (p:Person {id: $person})
        CREATE (:Agent {id: $id, name: 'Demand-response service (scripted, experimental)'})
               -[:ACTS_FOR {until: date($until), ops: ['set_setpoint']}]->(p)""",
                 {"person": DR_FOR, "id": DR_ID, "until": DR_UNTIL})


def limits_store(rows: list[dict], path) -> int:
    """A separate store holding only what the service needs: each unit's contents and their limits.
    No people, roles, network routes or decision history, so a leaked or misused read channel shows nothing else."""
    from coldguard import graphio
    if path.exists():
        shutil.rmtree(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = graphio.connect(path)
    try:
        conn.execute("""
            UNWIND $rows AS r
            MERGE (u:Unit {id: r.unit})
            MERGE (b:Batch {id: r.batch})
            MERGE (p:Product {name: r.product})
            MERGE (c:Category {name: r.category})
            MERGE (q:Requirement {id: r.requirement})
            SET q.min_c = r.min_c, q.max_c = r.max_c
            MERGE (u)-[:HOLDS]->(b)
            MERGE (b)-[:OF]->(p)
            MERGE (p)-[:IN]->(c)
            MERGE (c)-[:REQUIRES]->(q)""", {"rows": rows})
        return conn.execute("MATCH (n) RETURN count(n) AS n").fetchall()[0]["n"]
    finally:
        conn.close()


def demand_response(out: Callable[[str], None] = print) -> dict:
    """Optional, experimental: an automated demand-response service that may raise case setpoints.

    It has no authority of its own: a delegation from store manager P2 (set_setpoint only, until a date). It reads
    limits from a separate limits-only store over read-only MCP, and every change goes through the gateway."""
    from coldguard.agent import ScriptedAgent
    with environment("demand-response") as env:
        fleet, gw, worker = env
        s2 = gw.sites["S2"]
        worker.call(_delegate)
        s2.add_login(DR_ID, DR_SECRET)
        rows = worker.call(lambda c: c.execute(SITE_LIMITS, {"site": "S2"}).fetchall())
        lim_path = env.path.parent / "demand-response-limits"
        nodes = limits_store(rows, lim_path)
        s2.clock = lambda: DR_EVENT
        bot = ScriptedAgent(DR_ID, DR_SECRET, s2.urls["supervisor"], lim_path)
        out(f"  {DR_ID}, a scripted demand-response service (no AI), acts for store manager {DR_FOR} at S2: "
            f"set_setpoint only, until {DR_UNTIL}.")
        out(f"  It reads a limits-only store ({nodes} nodes: units, batches, products, limits) through {bot.channel}.")
        hidden = bot.read("MATCH (n) WHERE n:Person OR n:Role OR n:NetNode RETURN count(n) AS n")[0]["n"]
        out(f"      people, roles or network routes it can see: {hidden}")
        out(f"  Energy event, Wed 9 Dec 07:30 (inside S2's maintenance window). Plan: raise each case by {DR_RAISE_C:g}°C.")
        steps = []
        setpoints = {u[0]: u[5] for u in fleet_data.UNITS}
        for unit in ("U10", "U05", "U06"):
            lim = bot.limits(unit)
            what = ", ".join("{} {} {:g}..{:g}°C".format(r["batch"], r["requirement"], r["min_c"], r["max_c"])
                             for r in lim)
            want = setpoints[unit] + DR_RAISE_C
            s, b = bot.set_setpoint(unit, want)
            out(f"      {unit} ({what}): {setpoints[unit]:g} -> {want:g}°C -> HTTP {s}  {b['verdict']}  {b['headline']}")
            steps.append((unit, b["verdict"]))
            if b["verdict"] == "BLOCK" and b.get("allowed", {}).get("setpoint_c"):
                lo, hi = b["allowed"]["setpoint_c"]
                if hi > setpoints[unit]:
                    s, b = bot.set_setpoint(unit, hi)
                    out(f"         reads the allowed range {lo:g}..{hi:g}°C from the verdict, backs off to {hi:g}°C "
                        f"-> HTTP {s}  {b['verdict']}")
                    steps.append((f"{unit} backed off", b["verdict"]))
                else:
                    out(f"         allowed range {lo:g}..{hi:g}°C leaves no room above {setpoints[unit]:g}°C: "
                        f"the service leaves {unit} alone")
        s, b = bot.post("/api/units/U05/defrost", {})
        out(f"      {DR_ID} tries to start a defrost on U05 (not delegated) -> HTTP {s}  {b['verdict']}  {b['headline']}")
        steps.append(("defrost U05", b["verdict"]))
        s2.clock = lambda: DR_PEAK
        s, b = bot.set_setpoint("U10", 4.0)
        out(f"      17:30, outside the window: U10 to 4°C -> HTTP {s}  {b['verdict']}  {b['headline']}")
        steps.append(("U10 at 17:30", b["verdict"]))
        s2.clock = lambda: datetime(2027, 1, 6, 7, 30)
        s, b = bot.set_setpoint("U10", 4.0)
        out(f"      Wed 6 Jan 2027, delegation expired: U10 to 4°C -> HTTP {s}  {b['verdict']}  {b['headline']}")
        steps.append(("U10 after expiry", b["verdict"]))
        bot.close()
        return {"steps": steps, "channel": bot.channel, "limits_nodes": nodes, "hidden": hidden}


def guard_update(out: Callable[[str], None] = print) -> dict:
    """ColdGuard's own updates: a release that drops a check is held; a broken release rolls itself back."""
    from coldguard import guardupdate as gu
    with environment("guard-update") as env:
        fleet, gw, worker = env
        full = fleet_data.GUARD_CHECKS
        no_c2 = [c for c in full if c != "C2"]
        out(f"  Every store runs ColdGuard 1.0 (fallback 0.9). Checks: {', '.join(full)}.")
        r11 = gu.release("1.1", no_c2, "P5", "canary", ["S1"])
        out("  Release 1.1, signed by security lead P5, 'faster decisions'. Its manifest no longer lists C2.")
        a = worker.call(gu.install, r11, SCENE_TIME)
        out(f"      -> {a['verdict']}  {a['headline']}")
        out(f"         exposed: {', '.join(a['exposed']['C2']['batches'])} on {', '.join(a['exposed']['C2']['units'])}")
        forged = {**gu.release("1.1", full, "P5", "canary", ["S1"]), "checks": no_c2}
        out("  The same release with the manifest edited after signing:")
        out(f"      -> {worker.call(gu.assess, forged)['verdict']}  {worker.call(gu.assess, forged)['headline']}")
        out("  P1 (store manager) and P4 (contractor) review the exposure and approve:")
        a = worker.call(gu.install, r11, SCENE_TIME, approvals=["P1", "P4"])
        paths = "; ".join(" -> ".join(p) for p in a["approved_by"])
        out(f"      independent paths: {paths}")
        out(f"      S1 self-test: {a['installed'][0]['self_test']}. S1 now runs {worker.call(gu.running, 'S1')['running']}.")
        r12 = gu.release("1.2", full, "P5", "canary", ["S2"], config={"decide_timeout_s": 0.0})
        out("  Release 1.2 keeps every check but ships a broken decision timeout. Canary at S2:")
        b = worker.call(gu.install, r12, SCENE_TIME)
        rb = b["rolled_back"][0]
        out(f"      self-test failed ({rb['self_test']}) -> rolled back; S2 runs {rb['now_running']} again")
        return {"held": a["dropped"], "s1": worker.call(gu.running, "S1")["running"], "s2": rb["now_running"]}


def failsafe(out: Callable[[str], None] = print) -> dict:
    """The guard watches itself: when the graph stops answering, every gateway fails closed until a person clears it."""
    import threading
    import time as _time
    from coldguard.selfwatch import SelfWatch
    with environment("failsafe") as env:
        fleet, gw, worker = env
        env.poll()
        h1 = gw.sites["H1"]
        url, p3 = h1.urls["supervisor"], _login(h1, LAB_MANAGER)
        sw = SelfWatch(gw, worker, env.watchdog, timeout_s=0.0)
        first = sw.check_once()
        out(f"  Heartbeat: {'beat' if first['beat'] else 'missed'} (graph, {len(gw.sites)} gateways and the watchdog "
            "all answer)")
        out("  The graph hangs (simulated: a 3-second job blocks its only connection).")
        hang = threading.Thread(target=lambda: worker.call(lambda c: _time.sleep(3)), daemon=True)
        hang.start()
        _time.sleep(0.1)
        beat = sw.check_once()
        out(f"  Heartbeat: missed ({'; '.join(beat['failures'])}) -> every gateway fails closed")
        s, b = call("POST", url + "/api/units/U07/params", {"setpoint_c": 4.5}, p3)
        out(f"  P3 sets U07 to 4.5°C -> HTTP {s} {b.get('code')}: {b.get('error')}")
        hang.join()
        beat = sw.check_once()
        out(f"  The graph answers again; heartbeat probes pass ({not beat['failures']}) but it stays closed: "
            f"{beat['tripped'] is not None}")
        sw.clear("P5")
        out("  P5 checks and clears the fail-safe.")
        s2, b2 = call("POST", url + "/api/units/U07/params", {"setpoint_c": 4.5}, p3)
        out(f"  P3 sets U07 to 4.5°C -> HTTP {s2} {b2['verdict']}")
        return {"refused": s, "code": b.get("code"), "after_clear": b2["verdict"]}


PLC_ENDPOINT = "127.0.0.1:502"


def _plc_setpoint(endpoint: str = PLC_ENDPOINT) -> float:
    host, port = endpoint.rsplit(":", 1)
    m = ModbusClient(host, int(port))
    try:
        return decode(BY_NAME["setpoint_c"], m.read_holding(1, 0, 1)[0])
    finally:
        m.close()


def openplc(out: Callable[[str], None] = print, endpoint: str = PLC_ENDPOINT) -> dict:
    """U07's controller is a real OpenPLC runtime running plc/refrigeration.st (hardware-in-the-loop)."""
    from coldguard.sim.plc import PLCUnavailable
    try:
        ctx = environment("openplc", plc={"U07": endpoint})
        env = ctx.__enter__()
    except (PLCUnavailable, OSError) as e:
        out(f"  Skipped: {e}. Start OpenPLC and run  python tools/openplc_load.py  (see plc/README.md).")
        return {"skipped": str(e)}
    try:
        fleet, gw, worker = env
        u07 = fleet.sites["H1"].units["U07"]
        out(f"  U07 (blood fridge, 42 bags of red cells) is controlled by OpenPLC Runtime v3 at {endpoint},")
        out("  running our Structured Text program. ColdGuard's thermal model plays the fridge around it.")
        env.poll(30)
        out(f"  30 min later: air {u07.true_air_c:.1f}°C, {u07.state}, compressor {'on' if u07.compressor else 'off'}, "
            f"setpoint in the PLC {_plc_setpoint(endpoint):g}°C, restart delay {u07.cfg.comp_min_off_min} min "
            "(written by the watchdog)")
        h1 = gw.sites["H1"]
        url = h1.urls["supervisor"] + "/api/units/U07/params"
        s1, b1 = call("POST", url, {"setpoint_c": 20}, _login(h1, STOLEN))
        out(f"  Stolen contractor login, U07 -> 20°C through the gateway: HTTP {s1} {b1['verdict']}  {b1['headline']}")
        out(f"      setpoint in the PLC: {_plc_setpoint(endpoint):g}°C")
        s2, b2 = call("POST", url, {"setpoint_c": 4.5}, _login(h1, LAB_MANAGER))
        out(f"  Lab manager P3, U07 -> 4.5°C: HTTP {s2} {b2['verdict']}; setpoint in the PLC: {_plc_setpoint(endpoint):g}°C")
        out(f"  Attacker skips the gateway and writes 20°C straight to the PLC's own Modbus port ({endpoint}):")
        host, port = endpoint.rsplit(":", 1)
        m = ModbusClient(host, int(port))
        try:
            m.write_single(1, 0, encode(BY_NAME["setpoint_c"], 20.0))
        finally:
            m.close()
        out(f"      setpoint in the PLC: {_plc_setpoint(endpoint):g}°C")
        events = [e for e in env.poll(5) if e["unit"] == "U07"]
        _events(out, events)
        after = _plc_setpoint(endpoint)
        out(f"  Setpoint in the PLC after the watchdog's poll: {after:g}°C. Air {u07.true_air_c:.1f}°C.")
        return {"verdicts": [b1["verdict"], b2["verdict"]], "watchdog": [e["verdict"] for e in events],
                "plc_setpoint": after}
    finally:
        ctx.__exit__(None, None, None)


SCENES.update({"bypass": bypass, "lying": lying, "approvals": approvals, "demand-response": demand_response, "openplc": openplc,
               "guard-update": guard_update, "failsafe": failsafe})
