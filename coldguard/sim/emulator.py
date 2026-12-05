"""Emulated store: the devices ColdGuard protects, as an attacker or operator would see them.

Per site (from data/devices.json):
  - a Modbus/TCP server: one case controller per unit id (= its address on the store bus)
  - a supervisor web API (JSON over HTTP) with login, one endpoint per operation class
  - an independent sensor endpoint (separate port, separate path: the "ring 3" truth source)
  - a simulated clock: background thread at `speed` x real time, or `advance()` for tests

The emulator knows nothing about contents, people or policy. Those live only in the Relate graph.
Every endpoint here is deliberately as permissive as the products it imitates: protection is ColdGuard's job.
"""

from __future__ import annotations

import json
import secrets
import threading
import time
import urllib.error
import urllib.request
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from coldguard.protocols import modbus
from coldguard.protocols.registers import BY_ADDRESS, BY_NAME, decode, encode
from coldguard.sim import thermal
from coldguard.sim.controller import MODELS, STATE_CODE, CaseController, Config

# Alarm thresholds per kind of case (operator defaults, not regulation; regulation is in the graph).
ALARM_HIGH = {"chiller": 8.0, "freezer": -15.0, "blood_fridge": 6.0, "plasma_freezer": -25.0}
HISTORY_EVERY_S = 300          # supervisor logs every 5 simulated minutes
HISTORY_KEEP = 2016            # one week of 5-minute samples per unit
TICK_S = 10.0                  # controller logic resolution (physics sub-steps inside)


def make_controller(spec: dict, t_amb: float = 22.0) -> CaseController:
    model = MODELS[spec["model"]]
    cfg = Config(setpoint_c=float(spec["setpoint_c"]), alarm_high_c=ALARM_HIGH[spec["kind"]])
    for k, v in model.defaults.items():
        if k != "alarm_high_c":
            setattr(cfg, k, v)
    c = CaseController(spec["unit_id"], spec["address"], model, thermal.PRESETS[spec["kind"]], cfg, t_amb=t_amb)
    # Stagger defrost phases so a fleet does not defrost in lockstep.
    c._since_defrost_s = (spec["address"] * 97 * 60) % max(cfg.defrost_interval_min * 60, 1)
    return c


class SiteEmulator:
    def __init__(self, site_id: str, spec: dict, *, speed: float = 60.0, host: str = "127.0.0.1",
                 t_amb: float = 22.0, plc: dict | None = None):
        """plc: {unit_id: "host:port"} puts those units on a real OpenPLC runtime (coldguard/sim/plc.py)."""
        self.site_id, self.host, self.speed = site_id, host, speed
        self.supervisor = dict(spec["supervisor"])
        self.users = dict(self.supervisor.pop("users"))
        self.lock = threading.RLock()
        self.units = {u["unit_id"]: make_controller(u, t_amb) for u in spec["units"]}
        for uid, endpoint in (plc or {}).items():
            if uid in self.units:
                from coldguard.sim.plc import PLCController
                spec_u = next(u for u in spec["units"] if u["unit_id"] == uid)
                self.units[uid] = PLCController(spec_u, endpoint, t_amb)
        self.by_address = {c.address: c for c in self.units.values()}
        if len(self.by_address) != len(self.units):
            raise ValueError(f"{site_id}: duplicate Modbus address")
        self.sensors = {u["sensor"]: u["unit_id"] for u in spec["units"] if u.get("sensor")}
        self.sim_time_s = 0.0
        self.history: list[dict] = []
        self.events: list[dict] = []      # the supervisor's own log (an attacker can clear it)
        self.notify = {"enabled": True, "recipients": ["duty-phone"]}
        self.firmware = "1.0.0"
        self.debug_modbus = False
        self._tokens: dict[str, str] = {}   # token -> user
        self._next_log = 0.0
        self._stop = threading.Event()
        self._clock = None
        self._threads: list[threading.Thread] = []
        self.modbus = modbus.ModbusServer(self._modbus, host)
        self.http = _server(host, _supervisor_handler(self))
        self.sensor_http = _server(host, _sensor_handler(self))

    # ---- lifecycle ------------------------------------------------------------------------------
    @property
    def urls(self) -> dict:
        return {"supervisor": f"http://{self.host}:{self.http.server_address[1]}",
                "sensors": f"http://{self.host}:{self.sensor_http.server_address[1]}",
                "modbus": f"{self.host}:{self.modbus.port}"}

    def start(self, clock: bool = True) -> "SiteEmulator":
        if self._threads:          # idempotent: a second serve_forever per socket races on close
            return self
        for srv in (self.modbus, self.http, self.sensor_http):
            t = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
            t.start()
            self._threads.append(t)
        if clock:
            self._clock = threading.Thread(target=self._run_clock, daemon=True)
            self._clock.start()
        return self

    def stop(self) -> None:
        self._stop.set()
        for srv, t in zip((self.modbus, self.http, self.sensor_http), self._threads):
            srv.shutdown()
            t.join(timeout=5)
        for srv in (self.modbus, self.http, self.sensor_http):
            srv.server_close()
        if self._clock:
            self._clock.join(timeout=5)
        self._threads.clear()
        for c in self.units.values():
            if hasattr(c, "close"):
                c.close()

    def _run_clock(self, period: float = 0.25) -> None:
        last = time.monotonic()
        while not self._stop.wait(period):
            now = time.monotonic()
            self.advance((now - last) * self.speed)
            last = now

    def advance(self, seconds: float) -> None:
        """Advance simulated time (thread-safe)."""
        with self.lock:
            remaining = seconds
            while remaining > 1e-9:
                dt = min(TICK_S, remaining)
                for c in self.units.values():
                    c.tick(dt)
                self.sim_time_s += dt
                remaining -= dt
                if self.sim_time_s >= self._next_log:
                    self._log_history()
                    self._next_log = self.sim_time_s + HISTORY_EVERY_S

    def _log_history(self) -> None:
        for c in self.units.values():
            self.history.append({"t": round(self.sim_time_s), "unit": c.unit_id,
                                 "air_c": round(c.reported_air_c, 2), "state": c.state, "alarm": c.alarm_active})
        del self.history[:-HISTORY_KEEP * len(self.units)]

    def _event(self, who: str, op: str, detail: dict) -> None:
        self.events.append({"t": round(self.sim_time_s), "user": who, "operation": op, "detail": detail})

    # ---- Modbus ------------------------------------------------------------------------------------
    def _modbus(self, req: modbus.Request):
        with self.lock:
            c = self.by_address.get(req.unit)
            if c is None:
                raise modbus.ModbusError(modbus.ILLEGAL_ADDRESS, "no such unit")
            if req.fc == modbus.READ_HOLDING:
                return [self._read_reg(c, a) for a in range(req.address, req.address + req.count)]
            for i, raw in enumerate(req.values):
                self._write_reg(c, req.address + i, raw)
            return None

    @staticmethod
    def _read_reg(c: CaseController, address: int) -> int:
        reg = BY_ADDRESS.get(address)
        if reg is None:
            raise modbus.ModbusError(modbus.ILLEGAL_ADDRESS)
        live = {"reported_air_c": c.reported_air_c, "state": STATE_CODE[c.state],
                "alarm_active": int(c.alarm_active), "compressor": int(c.compressor), "cmd_start_defrost": 0}
        value = live[reg.name] if reg.name in live else getattr(c.cfg_shown or c.cfg, reg.name)
        return encode(reg, float(value))

    @staticmethod
    def _write_reg(c: CaseController, address: int, raw: int) -> None:
        reg = BY_ADDRESS.get(address)
        if reg is None or reg.operation is None:
            raise modbus.ModbusError(modbus.ILLEGAL_ADDRESS)
        value = decode(reg, raw)
        if reg.name == "cmd_start_defrost":
            if value == 1:
                c.start_defrost()
            return
        try:
            c.set_param(reg.name, value)
        except (ValueError, KeyError) as e:
            raise modbus.ModbusError(modbus.ILLEGAL_VALUE, str(e))

    # ---- supervisor operations (called by the HTTP handler) ------------------------------------
    def login(self, user: str, password: str) -> str | None:
        if self.users.get(user) == password:
            token = secrets.token_hex(16)
            self._tokens[token] = user
            self._event(user, "login", {})
            return token
        self._event(user, "login_failed", {})
        return None

    def user_for(self, token: str | None) -> str | None:
        return self._tokens.get(token) if token else None

    def unit_view(self, c: CaseController) -> dict:
        snap = c.snapshot()
        snap["config"] = asdict(c.cfg)
        return snap


# ---- HTTP plumbing ------------------------------------------------------------------------------------
class _Quiet(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _send(self, code: int, body) -> None:
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _body(self) -> dict:
        n = int(self.headers.get("Content-Length") or 0)
        if not n:
            return {}
        try:
            body = json.loads(self.rfile.read(n))
        except ValueError:
            return {}
        return body if isinstance(body, dict) else {}


def _server(host: str, handler) -> ThreadingHTTPServer:
    srv = ThreadingHTTPServer((host, 0), handler)
    srv.daemon_threads = True
    return srv


def _sensor_handler(site: SiteEmulator):
    class H(_Quiet):
        def do_GET(self):
            if self.path != "/sensors":
                return self._send(404, {"error": "not found"})
            with site.lock:
                out = {sid: {"unit": uid, "air_c": round(site.units[uid].true_air_c if site.units[uid].sensor_override is None
                                               else site.units[uid].sensor_override, 2),
                             "t": round(site.sim_time_s)} for sid, uid in site.sensors.items()}
            self._send(200, out)
    return H


def _supervisor_handler(site: SiteEmulator):
    """Endpoints mirror ColdGuard's operation classes (coldguard/policy_seed.cypher)."""

    class H(_Quiet):
        def _auth(self) -> str | None:
            h = self.headers.get("Authorization", "")
            token = h[7:] if h.startswith("Bearer ") else None
            user = site.user_for(token)
            if user is None:
                self._send(401, {"error": "login required"})
            return user

        def _unit(self, uid: str):
            c = site.units.get(uid)
            if c is None:
                self._send(404, {"error": f"no unit {uid}"})
            return c

        def do_GET(self):
            parts = self.path.strip("/").split("/")
            if parts == ["api", "info"]:   # unauthenticated banner, as real supervisors expose
                return self._send(200, {"site": site.site_id, **site.supervisor, "firmware": site.firmware})
            if not self._auth():
                return
            with site.lock:
                if parts == ["api", "units"]:
                    return self._send(200, [site.unit_view(c) for c in site.units.values()])
                if len(parts) == 3 and parts[:2] == ["api", "units"]:
                    c = self._unit(parts[2])
                    return c and self._send(200, site.unit_view(c))
                if parts == ["api", "history"]:
                    return self._send(200, site.history)
                if parts == ["api", "events"]:
                    return self._send(200, site.events)
                if parts == ["api", "notify"]:
                    return self._send(200, site.notify)
                if parts == ["api", "users"]:
                    return self._send(200, sorted(site.users))
            self._send(404, {"error": "not found"})

        def do_POST(self):
            parts = self.path.strip("/").split("/")
            body = self._body()
            if parts == ["api", "login"]:
                token = site.login(str(body.get("user", "")), str(body.get("password", "")))
                return self._send(200, {"token": token}) if token else self._send(403, {"error": "bad credentials"})
            who = self._auth()
            if not who:
                return
            with site.lock:
                try:
                    return self._post(parts, body, who)
                except (ValueError, KeyError, TypeError) as e:
                    return self._send(400, {"error": str(e)})

        def _post(self, parts, body, who):
            if len(parts) == 4 and parts[:2] == ["api", "units"]:
                c = self._unit(parts[2])
                if c is None:
                    return
                if parts[3] == "params":       # set_setpoint / set_defrost_* / set_alarm_limits
                    applied = {}
                    for name, value in body.items():
                        reg = BY_NAME.get(name)
                        if reg is None or reg.operation is None or name == "cmd_start_defrost":
                            raise KeyError(f"unknown parameter {name}")
                        c.set_param(name, value)
                        applied[name] = getattr(c.cfg, name)
                        site._event(who, reg.operation, {"unit": c.unit_id, name: applied[name]})
                    return self._send(200, {"unit": c.unit_id, "applied": applied})
                if parts[3] == "defrost":      # start_defrost
                    c.start_defrost()
                    site._event(who, "start_defrost", {"unit": c.unit_id})
                    return self._send(200, {"unit": c.unit_id, "defrost": "requested"})
            if parts == ["api", "notify"]:     # set_alarm_notify
                site.notify.update({k: body[k] for k in ("enabled", "recipients") if k in body})
                site._event(who, "set_alarm_notify", dict(site.notify))
                return self._send(200, site.notify)
            if parts == ["api", "users"]:      # manage_users
                if body.get("delete"):
                    site.users.pop(str(body["user"]), None)
                else:
                    site.users[str(body["user"])] = str(body["password"])
                site._event(who, "manage_users", {"user": body["user"], "delete": bool(body.get("delete"))})
                return self._send(200, sorted(site.users))
            if parts == ["api", "config", "restore"]:   # restore_config: bulk parameter load
                for uid, cfg in body.get("units", {}).items():
                    c = site.units[uid]
                    for name, value in cfg.items():
                        c.set_param(name, value)
                site._event(who, "restore_config", {"units": sorted(body.get("units", {}))})
                return self._send(200, {"restored": sorted(body.get("units", {}))})
            if parts == ["api", "firmware"]:   # firmware_update (emulated: records the version only)
                site.firmware = str(body["version"])
                site._event(who, "firmware_update", {"version": site.firmware})
                return self._send(200, {"firmware": site.firmware})
            if parts == ["api", "history", "clear"]:   # clear_history
                site.history.clear()
                site.events.clear()
                site._event(who, "clear_history", {})
                return self._send(200, {"cleared": True})
            if parts == ["api", "debug", "modbus"]:    # debug_modbus_tool: raw register write
                c = site.by_address[int(body["unit"])]
                site._write_reg(c, int(body["register"]), int(body["value"]) & 0xFFFF)
                site._event(who, "debug_modbus_tool", {k: body[k] for k in ("unit", "register", "value")})
                return self._send(200, {"written": True})
            self._send(404, {"error": "not found"})

    return H


# ---- fleet ------------------------------------------------------------------------------------------
class Fleet:
    """All sites' emulators, started together."""

    def __init__(self, devices: dict, *, speed: float = 60.0, host: str = "127.0.0.1", plc: dict | None = None):
        self.sites = {sid: SiteEmulator(sid, spec, speed=speed, host=host, plc=plc) for sid, spec in devices.items()}

    def start(self, clock: bool = True) -> "Fleet":
        for s in self.sites.values():
            s.start(clock)
        return self

    def stop(self) -> None:
        for s in self.sites.values():
            s.stop()

    def advance(self, seconds: float) -> None:
        for s in self.sites.values():
            s.advance(seconds)

    def __enter__(self):
        return self.start()   # start() is idempotent, so `with Fleet(d).start() as f` is fine

    def __exit__(self, *exc):
        self.stop()


# ---- tiny JSON client (stdlib only) ----------------------------------------------------------------
def call(method: str, url: str, body: dict | None = None, token: str | None = None, timeout: float = 5.0):
    """Return (status, json). Never raises on HTTP error codes."""
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"null")
