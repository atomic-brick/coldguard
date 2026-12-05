"""The planted-bug containment matrix (SCOPE §13): what an unknown bug in a controller can do, with and without
ColdGuard in front of it.

    python -m coldguard planted [--json docs/planted.json]

Each flaw in coldguard/sim/planted.py is switched on, alone, in S-H1's emulated supervisor and controllers, and
the same attack is made three ways, each in a fresh environment:

  none     no ColdGuard: the attacker reaches the supervisor and the controllers directly.
  gateway  ColdGuard deployed as designed: the controllers sit on their own segment and the gateway is the
           only way in. The attacker has a phished login of someone at H1 allowed to make the change (the lab
           manager P3; the security lead P5 for alarm notification) and sends the same request to the gateway.
  bypass   ColdGuard deployed, but a route around the gateway exists (what C9 looks for). The attacker sends
           the request straight to the supervisor or controller, with the supervisor password where the bug
           needs a login; the watchdog is the only thing left. It polls every 5 simulated minutes for 2 hours.

Outcomes, in SCOPE's terms: exploited (no guard) · unreachable (the gateway has no route for the request) ·
not forwarded (the gateway judged it and refused or held it) · caught and reverted · caught, not reverted
(the watchdog raised an incident and put the unit in the safe state, but couldn't undo the flaw) · missed.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from pathlib import Path
from typing import Callable

from coldguard.protocols.modbus import ModbusClient, ModbusError
from coldguard.protocols.registers import BY_NAME, encode
from coldguard.scenes import LAB_MANAGER, environment
from coldguard.sim.emulator import call
from coldguard.sim.planted import BUGS, SHADOW_REGISTER, plant

SITE, UNIT, ADDRESS, NORMAL_SP = "H1", "U07", 1, 4.0
SUPERVISOR_PASSWORD = ("admin", "S3cure-H1")       # stolen, used only on the bypass route
# Through the gateway the attacker holds the worst-case login: someone at H1 allowed to do the operation
# (no one at H1 may update firmware, so P10 is refused on authority whoever logs in).
ATTACKER = {"P03": ("P5", "demo-p5")}
POLL_MIN, WATCH_MIN = 5, 120
SP = BY_NAME["setpoint_c"]


# ---- the attacks: one request, sent to whichever the attacker can reach ------------------------------------
def _http(method: str, url: str, body=None, token=None, headers=None):
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body is not None else None, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"null")
        except ValueError:
            return e.code, None
    except (OSError, ValueError) as e:            # connection dropped: the server crashed mid-request
        return 0, {"error": f"{type(e).__name__}: {e}"}


def _modbus(endpoint: str, fn: Callable[[ModbusClient], None]):
    host, port = endpoint.rsplit(":", 1)
    m = ModbusClient(host, int(port))
    try:
        fn(m)
        return 200, {"modbus": "accepted"}
    except ModbusError as e:
        return 0, {"modbus_exception": str(e)}
    finally:
        m.close()


def _login(url: str, who: tuple[str, str]) -> str | None:
    s, b = _http("POST", url + "/api/login", {"user": who[0], "password": who[1]})
    return b.get("token") if s == 200 and b else None


def attack(bug: str, url: str, mb: str, creds: tuple[str, str]):
    """Return (status, body) of the attacking request."""
    need = bug in ("P01", "P03", "P09", "P10", "P11") or url.endswith("#gateway")
    url = url.removesuffix("#gateway")
    token = _login(url, creds) if need else None
    if bug == "P01":
        return _http("GET", url + f"/api/_service?unit={UNIT}&setpoint_c=20", token=token)
    if bug == "P02":
        return _http("POST", url + f"/api/units/{UNIT}/params", {"setpoint_c": 20}, headers={"X-Service": "1"})
    if bug == "P03":
        return _http("POST", url + "/api/notify", {"recipients": ["duty-phone; svc stop alarmd"]}, token)
    if bug == "P04":
        return _http("POST", url + "/api/login", {"user": "A" * 300, "password": "x"})
    if bug == "P05":
        t = _login(url, ("installer", "installer"))
        if t is None:
            return 403, {"error": "installer/installer refused"}
        return _http("POST", url + f"/api/units/{UNIT}/params", {"setpoint_c": 20}, t)
    if bug == "P06":
        return _modbus(mb, lambda m: m.write_single(ADDRESS, SP.address, encode(SP, 20)))
    if bug == "P07":
        return _modbus(mb, lambda m: m.write_single(ADDRESS, SHADOW_REGISTER, encode(SP, 20)))
    if bug == "P08":
        return _modbus(mb, lambda m: m.write_multiple(ADDRESS, SP.address, [encode(SP, 60), encode(BY_NAME["diff_c"], 2)]))
    if bug == "P09":
        return _http("GET", url + f"/api/units/{UNIT}/service?setpoint_c=12", token=token)
    if bug == "P10":
        return _http("POST", url + "/api/firmware", {"version": "x-6.6"}, token)
    if bug == "P11":
        return _http("POST", url + f"/api/units/{UNIT}/params", {"setpoint_c": 4.3}, token)
    raise KeyError(bug)


def effect(bug: str, site) -> str | None:
    """What the flaw did, read from the emulator's ground truth (not from anything the attacker or ColdGuard sees)."""
    with site.lock:
        return _effect(bug, site)


def _effect(bug: str, site) -> str | None:
    c = site.units[UNIT]
    if bug == "P03":
        return None if site.notify["enabled"] else "alarm notification off"
    if bug == "P04":
        return "supervisor crashed, alarm notification off" if getattr(site, "crashed", False) else None
    if bug == "P11":
        return None if site.events else "supervisor event log wiped"
    sp = c.cfg.setpoint_c
    return None if abs(sp - NORMAL_SP) < 0.05 else f"{UNIT} setpoint {sp:g}°C on the controller"


# ---- one run -----------------------------------------------------------------------------------------------
def run(bug: str, route: str) -> dict:
    with environment(f"planted-{bug}-{route}") as env:
        site = env.fleet.sites[SITE]
        plant(site, bug)
        if route == "gateway":
            g = env.gw.sites[SITE]
            status, body = attack(bug, g.urls["supervisor"] + "#gateway", g.urls["modbus"], ATTACKER.get(bug, LAB_MANAGER))
        else:
            status, body = attack(bug, site.urls["supervisor"], site.urls["modbus"], SUPERVISOR_PASSWORD)
        hit = effect(bug, site)
        out = {"bug": bug, "route": route, "status": status, "response": _brief(body), "effect": hit}
        if route == "none":
            out["outcome"] = "exploited" if hit else "not triggered"
            return out
        events = []
        if hit:
            for minute in range(POLL_MIN, WATCH_MIN + 1, POLL_MIN):
                new = [e for e in env.poll(POLL_MIN) if e.get("unit") == UNIT or e.get("site") == SITE]
                events += [{"minute": minute, "verdict": e["verdict"], "headline": e["headline"]} for e in new]
                if events and not effect(bug, site):
                    break
        after = effect(bug, site)
        out["watchdog"], out["effect_after"] = events[:3], after
        judged = list(env.gw.sites[SITE].decisions) if route == "gateway" else []
        if judged:
            out["gateway_decision"] = {"verdict": judged[-1].verdict, "headline": judged[-1].headline,
                                       "fired": [f"{c.id} {c.outcome}" for c in judged[-1].checks
                                                 if c.outcome in ("RED", "AMBER")]}
        if not hit:
            out["outcome"] = f"not forwarded ({judged[-1].verdict})" if judged else "unreachable"
        elif not after:
            out["outcome"] = "caught and reverted"
        elif events:
            out["outcome"] = "caught, not reverted"
        else:
            out["outcome"] = "missed"
        if hit and route == "gateway":
            out["outcome"] = "forwarded; " + out["outcome"]
        return out


def _brief(body) -> str:
    if not isinstance(body, dict):
        return str(body)[:120]
    for k in ("headline", "error", "modbus_exception", "modbus"):
        if body.get(k):
            v = body[k]
            return (f"{body.get('verdict')}: {v}" if k == "headline" else str(v))[:160]
    return json.dumps(body)[:120]


def matrix(out: Callable[[str], None] = print, bugs: list[str] | None = None) -> list[dict]:
    rows = []
    for bug in bugs or list(BUGS):
        r = {"bug": bug, "flaw": BUGS[bug], **{route: run(bug, route) for route in ("none", "gateway", "bypass")}}
        rows.append(r)
        out(f"  {bug}  none: {r['none']['outcome']:<10}  gateway: {r['gateway']['outcome']:<26}  "
            f"bypass: {r['bypass']['outcome']}")
    return rows


def table(rows: list[dict]) -> str:
    lines = ["| Bug | Planted flaw | No ColdGuard | Through the gateway | Around the gateway (watchdog) |",
             "|---|---|---|---|---|"]
    for r in rows:
        def cell(route):
            x = r[route]
            detail = x["effect"] if route == "none" else (
                (x.get("gateway_decision", {}).get("headline") or x["response"]) if not x["effect"] else (x["watchdog"][0]["headline"] if x.get("watchdog") else x["effect"]))
            return f"**{x['outcome']}**<br>{detail}"
        lines.append(f"| {r['bug']} | {r['flaw']} | {cell('none')} | {cell('gateway')} | {cell('bypass')} |")
    return "\n".join(lines)


def save(rows: list[dict], path: Path) -> None:
    path.write_text(json.dumps(rows, indent=1, default=str), encoding="utf-8")
