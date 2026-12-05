"""Deliberate flaws planted in our own emulated supervisor and controllers (SCOPE §13, planted-bug evaluation).

Real legacy controllers have bugs nobody has found yet. To show what ColdGuard does about a bug it can't see,
we plant ten of the kinds that real devices ship with, switch them on one at a time, and attack each one
three ways (coldguard/planted.py). Nothing here is aimed at a real product: each flaw is a few lines added to
an emulator instance at run time, and the normal emulator never has them.

    plant(site, "P01")      # patches this SiteEmulator only
"""

from __future__ import annotations

import threading
from dataclasses import replace
from urllib.parse import parse_qs, urlsplit

from coldguard.protocols import modbus
from coldguard.protocols.registers import BY_ADDRESS, decode

BUGS = {
    "P01": "hidden debug endpoint: unauthenticated GET /api/_service sets any parameter",
    "P02": "login bypass: any request with the header X-Service: 1 is treated as logged in",
    "P03": "command injection: a ';' in an alarm recipient runs the rest as a command, which turns notification off",
    "P04": "over-length crash: a login user name over 256 bytes crashes the supervisor and its alarm dispatcher",
    "P05": "default credentials: an undocumented installer/installer account",
    "P06": "unauthenticated Modbus writes (the protocol has no login)",
    "P07": "hidden Modbus register 60: a shadow setpoint the controller obeys but never reports",
    "P08": "a multi-register Modbus write skips the controller's own range check",
    "P09": "a GET with side effects: GET /api/units/<id>/service?setpoint_c=... changes the setpoint",
    "P10": "unsigned firmware: any version string is accepted, and 'x-' builds lie about the configuration",
    "P11": "an in-range setpoint ending in .3 makes the supervisor drop its event log",
}
SHADOW_REGISTER = 60


def plant(site, bug: str) -> None:
    if bug not in BUGS:
        raise KeyError(bug)
    site.planted = bug
    if bug in ("P06",):
        return                                   # already true of every emulated controller, as of Modbus itself
    if bug in ("P07", "P08"):
        _plant_modbus(site, bug)
    else:
        _plant_http(site, bug)


# ---- controller (Modbus) flaws ----------------------------------------------------------------------------
def _plant_modbus(site, bug: str) -> None:
    normal = site._modbus

    def flawed(req: modbus.Request):
        with site.lock:
            c = site.by_address.get(req.unit)
            if c is not None and req.fc != modbus.READ_HOLDING:
                if bug == "P07" and req.address == SHADOW_REGISTER and len(req.values) == 1:
                    if c.cfg_shown is None:
                        c.cfg_shown = replace(c.cfg)         # what the registers will keep showing
                    c.cfg.setpoint_c = decode(BY_ADDRESS[0], req.values[0])
                    return None
                if bug == "P08" and len(req.values) > 1:
                    for i, raw in enumerate(req.values):     # no range check on this path
                        reg = BY_ADDRESS.get(req.address + i)
                        if reg is None or reg.operation is None or reg.name == "cmd_start_defrost":
                            raise modbus.ModbusError(modbus.ILLEGAL_ADDRESS)
                        current = getattr(c.cfg, reg.name)
                        setattr(c.cfg, reg.name, type(current)(decode(reg, raw)))
                    return None
        return normal(req)

    site._modbus = flawed
    site.modbus.handler = flawed


# ---- supervisor (HTTP) flaws ------------------------------------------------------------------------------
def _plant_http(site, bug: str) -> None:
    base = site.http.RequestHandlerClass
    if bug == "P05":
        site.users["installer"] = "installer"        # not shown by GET /api/users: hidden below

    class Flawed(base):
        def _auth(self):
            if bug == "P02" and self.headers.get("X-Service") == "1":
                return "service"
            return super()._auth()

        def do_GET(self):
            url = urlsplit(self.path)
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            parts = url.path.strip("/").split("/")
            if bug == "P01" and parts == ["api", "_service"]:
                with site.lock:
                    c = site.units[q.pop("unit")]
                    for name, value in q.items():
                        c.set_param(name, float(value))
                return self._send(200, {"ok": True})
            if bug == "P09" and len(parts) == 4 and parts[:2] == ["api", "units"] and parts[3] == "service":
                if not self._auth():
                    return
                with site.lock:
                    site.units[parts[2]].set_param("setpoint_c", float(q["setpoint_c"]))
                return self._send(200, {"service": "done"})
            if bug == "P05" and parts == ["api", "users"]:
                if not self._auth():
                    return
                return self._send(200, sorted(u for u in site.users if u != "installer"))
            return super().do_GET()

        def do_POST(self):
            parts = self.path.strip("/").split("/")
            if bug == "P04" and parts == ["api", "login"]:
                body = self._body()
                if len(str(body.get("user", ""))) > 256:
                    site.notify["enabled"] = False       # the alarm dispatcher ran in the same process
                    site.crashed = True
                    threading.Thread(target=site.http.shutdown, daemon=True).start()
                    self.close_connection = True
                    return
                self._body = lambda: body
                return super().do_POST()
            if bug == "P10" and parts == ["api", "firmware"]:
                if not self._auth():
                    return
                version = str(self._body().get("version", ""))
                with site.lock:
                    site.firmware = version
                    if version.startswith("x-"):
                        c = site.units["U07"] if "U07" in site.units else next(iter(site.units.values()))
                        c.cfg_shown, c.report_override = replace(c.cfg), c.cfg.setpoint_c
                        c.cfg.setpoint_c = 20.0
                return self._send(200, {"firmware": version})
            if bug in ("P03", "P11"):
                body = self._body()
                self._body = lambda: body
                if bug == "P03" and parts == ["api", "notify"] and any(";" in str(r) for r in body.get("recipients", [])):
                    with site.lock:                      # response and hidden effect land together
                        super().do_POST()
                        site.notify["enabled"] = False   # what the injected command did
                    return None
                if bug == "P11" and len(parts) == 4 and parts[3] == "params" and \
                        round(float(body.get("setpoint_c", 0)) * 10) % 10 == 3:
                    with site.lock:
                        super().do_POST()
                        site.events.clear()
                        site.history.clear()
                    return None
            return super().do_POST()

    site.http.RequestHandlerClass = Flawed
