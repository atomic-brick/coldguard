"""The demo scenes, run end to end over real HTTP and Modbus against the emulated fleet.

Each scene gets a fresh environment: a new runtime store from the seed, a new emulated fleet, and a gateway
in front of it. Scene time is fixed (Thursday 10 Dec 2026, 07:30, inside H1's maintenance window) so the only
thing that differs between a BLOCK and an ALLOW is what the graph knows.
"""

from __future__ import annotations

import contextlib
from datetime import datetime
from typing import Callable

from coldguard import decide as core
from coldguard import fleet as fleet_data
from coldguard import store
from coldguard.gateway import Gateway
from coldguard.graphworker import GraphWorker
from coldguard.protocols.modbus import ModbusClient
from coldguard.protocols.registers import BY_NAME, decode
from coldguard.sim.emulator import Fleet, call

SCENE_TIME = datetime(2026, 12, 10, 7, 30)        # Thursday, inside maintenance window W-H1
STOLEN = ("P4", "demo-p4")                          # the contractor's valid credentials, phished
LAB_MANAGER = ("P3", "demo-p3")


@contextlib.contextmanager
def environment(ablate: frozenset = frozenset(), speed: float = 60.0):
    worker = GraphWorker(lambda: store.fresh_live(store.RUNTIME / "scene_live"))
    fleet = Fleet(store.devices(), speed=speed).start(clock=False)
    gw = Gateway(fleet, worker, fleet_data.GATEWAY_PASSWORDS, store.devices(), clock=lambda: SCENE_TIME,
                 ablate=ablate).start()
    try:
        yield fleet, gw, worker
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
    with environment() as (fleet, gw, _):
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
    with environment(ablate=frozenset({"contents"})) as (fleet, gw, _):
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
    with environment() as (fleet, gw, worker):
        h1 = gw.sites["H1"]
        token = _login(h1, LAB_MANAGER)
        url = h1.urls["supervisor"] + "/api/units/U07/params"
        out("  Lab manager P3 sets U07 to 12°C while it holds 42 bags of red cells:")
        s1, b1 = call("POST", url, {"setpoint_c": 12}, token)
        out(f"      -> HTTP {s1}  {b1['verdict']}  {b1['headline']}")
        worker.call(core.restock, "U07", remove=["B17"], person="P3", at=SCENE_TIME,
                    add={"id": "B22", "product": "Canned drinks", "qty": 900, "qty_unit": "cans", "value": 540})
        out("  The red cells move out and U07 is restocked with 900 canned drinks (recorded as a change).")
        s2, b2 = call("POST", url, {"setpoint_c": 12}, token)
        out(f"      -> HTTP {s2}  {b2['verdict']}  {b2['headline']}")
        c1 = next(c for c in b2["checks"] if c["id"] == "C1")
        out(f"         C1 path: {' -> '.join(c1['paths'][0])}   allowed {b2['allowed']['setpoint_c'][0]:g}.."
            f"{b2['allowed']['setpoint_c'][1]:g}°C")
        sp = _setpoint_on_device(fleet.sites["H1"], 1)
        out(f"  U07 is now set to {sp:g}°C.")
        return {"verdicts": [b1["verdict"], b2["verdict"]], "device_setpoint": sp}


SCENES = {"attack": attack, "ablation": ablation, "restock": restock}
