"""The gateway: the only network path to a site's controllers (SCOPE §2, §13 ring 2).

For each site it serves the same two interfaces the site already has, a supervisor JSON API and Modbus/TCP,
and puts a decision in front of every change:

    client -> gateway (authenticate the person, parse strictly, map to an operation class)
           -> decide() on the graph thread (dry run, checks, verdict with evidence)
           -> ALLOW: rebuild a clean request and send it upstream    HOLD: 202, not applied    BLOCK: 403
           -> record() the Change and its Evaluation

Raw client bytes are never forwarded: HTTP bodies are rebuilt from validated fields, Modbus frames from parsed
fields. Reads pass through after login. Passwords never reach the graph: they are kept as salted hashes
(coldguard/accounts.py), with failed-login lockout and suspension of accounts that keep getting blocked.
A caller with no authority path for a change gets the verdict but not the evidence: what is in the unit, its
limits and its time to harm are withheld.
"""

from __future__ import annotations

import math
import threading
from datetime import datetime
from http.server import ThreadingHTTPServer
from typing import Callable

from coldguard import decide as core
from coldguard.accounts import TOKEN_TTL_S, Accounts
from coldguard import errors, guardupdate
from coldguard.adapters import ModbusAdapter
from coldguard.graphworker import GraphTimeout, GraphWorker
from coldguard.protocols import modbus
from coldguard.protocols.registers import BY_ADDRESS, BY_NAME, REGISTERS, decode
from coldguard.sim.controller import Config
from coldguard.sim.emulator import _Quiet, call

Q_ADDRESSES = """
MATCH (:Store {id: $site})-[:HAS_RACK]->(:Rack)-[:COOLS]->(u:Unit)
RETURN u.id AS unit, u.modbus_address AS address ORDER BY unit
"""
CONFIG_REGS = [r for r in REGISTERS if r.address < 9]          # 0..8: the writable configuration


class Refused(Exception):
    def __init__(self, status: int, body: dict):
        super().__init__(body.get("error") or body.get("verdict"))
        self.status, self.body = status, body


class SiteGateway:
    def __init__(self, site_id: str, upstream: dict, upstream_user: tuple[str, str], worker: GraphWorker,
                 passwords: dict[str, str], *, clock: Callable[[], datetime] = datetime.now,
                 ablate: frozenset = frozenset(), modbus_person: str | None = None, host: str = "127.0.0.1",
                 audit=None, accounts: Accounts | None = None, change_lock=None):
        self.site, self.upstream, self.worker, self.clock = site_id, upstream, worker, clock
        self.ablate, self.modbus_person, self.host = ablate, modbus_person, host
        self.accounts = accounts or Accounts(passwords)
        self._upstream_user = upstream_user
        self._upstream_token: str | None = None
        self._tokens: dict[str, tuple[str, float, int]] = {}  # token -> (person, expires at, session epoch)
        # decide -> apply -> record is atomic across the whole fleet: every site shares one graph revision, so a
        # per-site lock let another site's record make this one stale after its write had reached a controller.
        # One process only: several gateway processes would need a lease in the graph (not built).
        self.lock = change_lock or threading.RLock()
        self.decisions: list[core.Decision] = []
        self.audit = audit
        self.failsafe: str | None = None      # set by the self-watchdog; while set, nothing passes (fail closed)
        self.decide_timeout_s = 10.0
        self.held: dict[str, tuple[core.Decision, Callable[[], object]]] = {}   # evaluation id -> (decision, apply)
        rows = worker.call(lambda c: c.execute(Q_ADDRESSES, {"site": site_id}).fetchall())
        self.address_of = {r["unit"]: r["address"] for r in rows}
        self.unit_at = {a: u for u, a in self.address_of.items()}
        self.http = ThreadingHTTPServer((host, 0), _handler(self))
        self.http.daemon_threads = True
        self.modbus = modbus.ModbusServer(self._modbus, host)
        self._threads: list[threading.Thread] = []

    # ---- lifecycle ----------------------------------------------------------------------------------
    @property
    def urls(self) -> dict:
        return {"supervisor": f"http://{self.host}:{self.http.server_address[1]}",
                "modbus": f"{self.host}:{self.modbus.port}"}

    def start(self) -> "SiteGateway":
        if not self._threads:
            for srv in (self.http, self.modbus):
                t = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
                t.start()
                self._threads.append(t)
        return self

    def stop(self) -> None:
        for srv, t in zip((self.http, self.modbus), self._threads):
            srv.shutdown()
            t.join(timeout=5)
        for srv in (self.http, self.modbus):
            srv.server_close()
        self._threads.clear()

    # ---- people ---------------------------------------------------------------------------------------
    def authenticate(self, person: str, password: str) -> tuple[str | None, str | None]:
        """(token, None) on success, (None, why) otherwise."""
        import secrets
        why = self.accounts.check(person, password)
        if why:
            return None, why
        token = secrets.token_hex(16)
        self._tokens[token] = (person, self.accounts.now() + TOKEN_TTL_S, self.accounts.epoch(person))
        return token, None

    def login(self, person: str, password: str) -> str | None:
        return self.authenticate(person, password)[0]

    def add_login(self, person: str, password: str) -> None:
        """Give a client created at run time (the demand-response scene's service) a gateway login."""
        self.accounts.add(person, password)

    def person_for(self, token: str | None) -> str | None:
        """Who a token belongs to, or None. A suspended account's token answers None too: see session()."""
        person, why = self.session(token)
        return None if why else person

    def session(self, token: str | None) -> tuple[str | None, str | None]:
        """(person, None) for a live session; (person or None, why) otherwise. A token dies when it expires or
        when its account is suspended (the account's session epoch moves on), and stays dead after the
        suspension is cleared: the owner logs in again."""
        found = self._tokens.get(token) if token else None
        if found is None:
            return None, "BAD_REQUEST"
        person, expires, epoch = found
        if self.accounts.now() >= expires:
            self._tokens.pop(token, None)
            return None, "BAD_REQUEST"
        if person in self.accounts.suspended:      # said plainly while it lasts; the token is already dead
            return person, "SUSPENDED"
        if epoch != self.accounts.epoch(person):   # issued before a suspension: dead even once it is cleared
            self._tokens.pop(token, None)
            return None, "BAD_REQUEST"
        return person, None

    def unsuspend(self, person: str, by: str) -> dict:
        """Another person with authority at this site clears a suspended account."""
        if person not in self.accounts.suspended:
            raise core.NotApproved(f"{person} is not suspended")
        if by == person or by in self.accounts.suspended:
            raise core.NotApproved(f"{by} can't clear this suspension")
        path = self.worker.call(lambda c: c.execute(core.Q_ANY_AUTHORITY, {
            "site": self.site, "person": by, "today": self.clock().date().isoformat()}).fetchall())
        if not path:
            raise core.NotApproved(f"{by} has no authority path to {self.site}")
        self.accounts.clear(person)
        return {"cleared": person, "by": by, "path": path[0]["path"]}

    def may_see_evidence(self, person: str) -> bool:
        """Listing decisions shows their evidence only to a person with an authority path at this site."""
        return bool(self.worker.call(lambda c: c.execute(core.Q_ANY_AUTHORITY, {
            "site": self.site, "person": person, "today": self.clock().date().isoformat()}).fetchall()))

    def _suspend_record(self, person: str, why: str, at: datetime) -> None:
        def _rec(conn):
            conn.execute("CREATE (:Incident {id: $id, kind: 'probing', person: $person, site: $site, at: datetime($at), "
                         "reason: $why})", {"id": f"INC-PROBE-{self.site}-{person}-{at:%Y%m%d%H%M%S}",
                                            "person": person, "site": self.site, "at": at.isoformat(), "why": why})
        self.worker.call(_rec)

    # ---- upstream -------------------------------------------------------------------------------------
    def _up(self, method: str, path: str, body: dict | None = None):
        if self._upstream_token is None:
            user, pw = self._upstream_user
            status, r = call("POST", self.upstream["supervisor"] + "/api/login", {"user": user, "password": pw})
            if status != 200:
                raise Refused(502, {"error": "gateway cannot log in to the supervisor"})
            self._upstream_token = r["token"]
        return call(method, self.upstream["supervisor"] + path, body, self._upstream_token)

    def _mb(self) -> modbus.ModbusClient:
        host, port = self.upstream["modbus"].split(":")
        return modbus.ModbusClient(host, int(port))

    def read_config(self, unit: str) -> Config:
        with ModbusAdapter(self.upstream["modbus"]) as dev:
            vals = dev.read_config(self.address_of[unit])
        vals["alarm_enabled"] = bool(vals["alarm_enabled"])
        return Config(**vals)

    # ---- the guarded write ------------------------------------------------------------------------------
    def guarded(self, person: str, op: str, unit: str | None, params: dict, apply: Callable[[], object],
                *, source: str = "gateway"):
        """Judge one change and apply it only on ALLOW. Returns (decision, upstream result or None)."""
        with self.lock:
            if person in self.accounts.suspended:      # probing: refuse without judging, until a person clears it
                raise Refused(errors.http("SUSPENDED"), errors.body(
                    "SUSPENDED", f"{person} is suspended ({self.accounts.suspended[person]}); another person with "
                    "authority at this site must clear it"))
            if self.failsafe:                         # fail closed: nothing passes until a person clears it
                raise Refused(errors.http("GUARD_UNAVAILABLE"), errors.body(
                    "GUARD_UNAVAILABLE", f"ColdGuard is in its fail-safe state ({self.failsafe}); no change is "
                    "applied and the controllers keep their last approved settings"))
            extra = {}
            reading = unit
            try:
                current = self.read_config(unit) if unit in self.address_of else None
                if op == "restore_config":            # every unit a restore writes is judged on its live config
                    extra["current"] = {}
                    for reading in sorted(params.get("values") or {}):
                        if reading in self.address_of:
                            extra["current"][reading] = self.read_config(reading)
            except Exception as e:                    # an unreadable controller is a refusal, never a dropped call
                raise Refused(errors.http("GUARD_UNAVAILABLE"), errors.body(
                    "GUARD_UNAVAILABLE", f"the guard could not read {reading}'s controller ({type(e).__name__}); "
                    "nothing was applied")) from None
            if op == "set_alarm_notify":
                extra["notify"] = self._up("GET", "/api/notify")[1]
            p = core.Proposal(person, op, self.site, unit, params, at=self.clock(), source=source)

            def _judge(conn):              # the checks this store's installed ColdGuard release runs
                return core.decide(conn, p, current=current, extra=extra,
                                   ablate=frozenset(self.ablate) | guardupdate.ablations(conn, self.site))
            try:
                d = self.worker.call(_judge, timeout=self.decide_timeout_s)
            except GraphTimeout as e:
                raise Refused(errors.http("TIMEOUT"), errors.body("TIMEOUT", f"{e}; nothing was applied")) from None
            except Exception as e:                    # any failure to judge is a refusal, never a pass
                raise Refused(errors.http("GUARD_UNAVAILABLE"), errors.body(
                    "GUARD_UNAVAILABLE", f"the guard could not judge this change ({type(e).__name__}); "
                    "nothing was applied")) from None
            result, applied = None, False
            try:
                if d.verdict == "ALLOW":
                    result = apply()
                    applied = True
            finally:                       # recorded even when the upstream write fails (applied=False)
                d = self._record(d, applied, _judge, current, extra)
            self.decisions.append(d)
            if self.accounts.note(person, d.verdict, p.at):
                self._suspend_record(person, self.accounts.suspended[person], p.at)
            if d.verdict in ("HOLD", "BLOCK"):
                self.held[d.evaluation_id] = (d, apply)
            return d, result

    def _record(self, d: core.Decision, applied: bool, judge, current, extra) -> core.Decision:
        """Record a decision. If the graph moved between the decision and a write that reached a controller (an
        inventory update made outside the gateway can still do that), the change is judged again on the graph as
        it is now and recorded in the same graph call, so nothing can move in between. If the new verdict no
        longer allows it, the write is undone at once and the caller is told: a controller change is never left
        out of the graph."""
        try:
            self.worker.call(core.record, d, applied=applied, audit=self.audit)
            return d
        except core.StaleDecision as stale:
            if not applied:
                raise

            def again(conn):
                d2 = judge(conn)
                if d2.verdict == "ALLOW":
                    core.record(conn, d2, applied=True, audit=self.audit)
                return d2
            d2 = self.worker.call(again)
            if d2.verdict == "ALLOW":
                return d2
            restored = self._undo(d2.proposal, current, extra)
            self.worker.call(core.record, d2, applied=False, audit=self.audit,
                             change_status="undone" if restored else "applied_unrecorded")
            self.decisions.append(d2)
            raise Refused(errors.http("CONFLICT"), errors.body(
                "CONFLICT", f"the graph changed while this change was being applied ({stale}); judged again: "
                f"{d2.verdict}: {d2.headline}. " + (
                    "The previous value was restored; nothing changed." if restored else
                    "It could not be undone here; the watchdog will restore the approved value."),
                evaluation=d2.evaluation_id)) from None

    def _undo(self, p: core.Proposal, current, extra) -> bool:
        """Write back what a unit held before an allowed write, for writes of controller parameters."""
        if p.op == "restore_config":
            before = {u: (extra.get("current") or {}).get(u) for u in (p.params.get("values") or {})}
        elif p.unit and current is not None and p.op not in ("start_defrost",):
            before = {p.unit: current}
        else:
            return False
        try:
            for unit, cfg in before.items():
                if cfg is None:
                    return False
                fields = (p.params.get("values") or {}).get(unit, {}) if p.op == "restore_config" else p.params
                old = {k: getattr(cfg, k) for k in fields if hasattr(cfg, k)}
                if not old or self._up("POST", f"/api/units/{unit}/params", old)[0] != 200:
                    return False
            return True
        except Exception:              # an unreachable controller: the watchdog restores it on its next poll
            return False

    def approve(self, evaluation: str, approver: str, reason: str) -> dict:
        """One approval; applies the held change when enough independent approvers have signed."""
        with self.lock:
            if evaluation not in self.held:
                raise core.NotApproved(f"no held change {evaluation} at {self.site}")
            if self.failsafe:                         # fail closed: approvals don't apply anything either
                raise Refused(errors.http("GUARD_UNAVAILABLE"), errors.body(
                    "GUARD_UNAVAILABLE", f"ColdGuard is in its fail-safe state ({self.failsafe}); no approval is "
                    "accepted until a person clears it"))
            if approver in self.accounts.suspended:   # a suspended account can't approve either
                raise Refused(errors.http("SUSPENDED"), errors.body(
                    "SUSPENDED", f"{approver} is suspended ({self.accounts.suspended[approver]}); another person "
                    "with authority at this site must clear it"))
            d, apply = self.held[evaluation]
            at = self.clock()

            def _approve(conn):
                conn.autocommit = False
                try:
                    r = core.approve(conn, d, approver, reason, at)
                    conn.commit()
                    return r
                except BaseException:
                    conn.rollback()
                    raise
                finally:
                    conn.autocommit = True

            r = self.worker.call(_approve)
            if r["complete"]:
                fresh = self.worker.call(lambda c: c.execute(core.Q_REV).fetchall()[0]["rev"]) == d.rev
                if not fresh:
                    raise core.StaleDecision("the graph changed since this decision; submit the change again")
                p = d.proposal
                units = list(p.params.get("values") or {}) if p.op == "restore_config" else [p.unit] if p.unit else []
                try:
                    before = {u: self.read_config(u) for u in units if u in self.address_of}
                except Exception as e:     # can't undo what we can't read: don't apply
                    raise Refused(errors.http("GUARD_UNAVAILABLE"), errors.body(
                        "GUARD_UNAVAILABLE", f"the guard could not read the controller ({type(e).__name__}); "
                        "nothing was applied")) from None
                result = apply()
                try:
                    r["evaluation"] = self.worker.call(core.apply_approved, d, self.audit, at)
                except core.StaleDecision as stale:   # the graph moved while the write was in flight
                    restored = self._undo(p, before.get(p.unit), {"current": before})
                    self.worker.call(core.record, d, applied=False, audit=self.audit,
                                     change_status="undone" if restored else "applied_unrecorded")
                    del self.held[evaluation]
                    raise core.StaleDecision(
                        f"the graph changed while the approved change was being applied ({stale}); " + (
                            "it was undone, submit it again" if restored else
                            "it could not be undone here; the watchdog will restore the approved value")) from None
                r["result"] = result
                del self.held[evaluation]
            return r

    # ---- Modbus ---------------------------------------------------------------------------------------
    def _modbus(self, req: modbus.Request):
        unit = self.unit_at.get(req.unit)
        if unit is None:
            raise modbus.ModbusError(modbus.ILLEGAL_ADDRESS, "no such unit behind this gateway")
        clean = modbus.Request(req.tid, req.unit, req.fc, req.address, req.count, req.values)
        if req.fc == modbus.READ_HOLDING:
            m = self._mb()
            try:
                return m.read_holding(clean.unit, clean.address, clean.count)
            finally:
                m.close()
        # writes: every register must be a known, writable one; group them into operation classes
        params, ops = {}, set()
        for i, raw in enumerate(req.values):
            reg = BY_ADDRESS.get(req.address + i)
            if reg is None or reg.operation is None:
                raise modbus.ModbusError(modbus.ILLEGAL_ADDRESS)
            ops.add(reg.operation)
            if reg.name != "cmd_start_defrost":
                params[reg.name] = float(decode(reg, raw))
            elif raw != 1:
                raise modbus.ModbusError(modbus.ILLEGAL_VALUE)
        if len(ops) != 1:
            raise modbus.ModbusError(modbus.ILLEGAL_FUNCTION, "one operation class per write")
        op = ops.pop()

        def apply():
            m = self._mb()
            try:
                if clean.fc == modbus.WRITE_SINGLE:
                    m.write_single(clean.unit, clean.address, clean.values[0])
                else:
                    m.write_multiple(clean.unit, clean.address, list(clean.values))
            finally:
                m.close()

        try:
            d, _ = self.guarded(self.modbus_person or f"modbus:{self.site}", op, unit, params, apply, source="modbus")
        except Refused as e:                  # the guard couldn't judge: refuse, never pass the write through
            raise modbus.ModbusError(modbus.DEVICE_FAILURE, e.body.get("error", "guard unavailable")) from None
        if d.verdict != "ALLOW":
            raise modbus.ModbusError(modbus.ILLEGAL_FUNCTION, d.headline)   # refused by policy
        return None


def _handler(gw: SiteGateway):
    class H(_Quiet):
        def _person(self) -> str | None:
            h = self.headers.get("Authorization", "")
            person, why = gw.session(h[7:] if h.startswith("Bearer ") else None)
            if why == "SUSPENDED":
                self._send(errors.http("SUSPENDED"), errors.body(
                    "SUSPENDED", f"{person} is suspended ({gw.accounts.suspended.get(person, '')}); another person "
                    "with authority at this site must clear it"))
                return None
            if why:
                self._send(401, errors.body("BAD_REQUEST", "log in to the ColdGuard gateway"))
                return None
            return person

        def do_GET(self):
            path = self.path
            if path == "/api/coldguard/health":   # answered even in fail-safe: the heartbeat checks we're alive
                return self._send(200, {"ok": gw.failsafe is None, "failsafe": gw.failsafe, "site": gw.site})
            if path == "/api/info":
                status, body = gw._up("GET", path)
                return self._send(status, {**(body or {}), "guarded_by": "ColdGuard gateway"})
            person = self._person()
            if not person:
                return
            if path in ("/api/coldguard/held", "/api/coldguard/decisions"):
                full = gw.may_see_evidence(person)
                if path == "/api/coldguard/held":
                    return self._send(200, [{"evaluation": k, "verdict": d.verdict,
                                             "headline": d.headline if full else WITHHELD,
                                             "needed": core.approvers_needed(d)} for k, (d, _) in gw.held.items()])
                return self._send(200, [d.to_dict() if full else withheld_view(d) for d in gw.decisions])
            if _known_read(gw, path):            # reads are allow-listed too: a GET can have side effects
                if not gw.may_see_evidence(person):   # a login is not a reason to read this site
                    return self._send(errors.http("REFUSED"), errors.body(
                        "REFUSED", f"{person} has no authority path to {gw.site}; reads are for people who work "
                        "there"))
                status, body = gw._up("GET", path)
                return self._send(status, body)
            self._send(404, {"error": "not a read this gateway forwards"})

        def do_POST(self):
            parts = self.path.strip("/").split("/")
            body = self._body()
            if parts == ["api", "login"]:
                token, why = gw.authenticate(str(body.get("user", "")), str(body.get("password", "")))
                return self._send(200, {"token": token}) if token else self._send(403, {"error": why})
            person = self._person()
            if not person:
                return
            if parts == ["api", "coldguard", "approve"]:
                try:
                    r = gw.approve(str(body.get("evaluation", "")), person, str(body.get("reason", "")))
                except (core.NotApproved, core.StaleDecision) as e:
                    return self._send(errors.http("CONFLICT"), errors.body("CONFLICT", str(e)))
                except Refused as e:
                    return self._send(e.status, e.body)
                return self._send(200, r)
            if parts == ["api", "coldguard", "unsuspend"]:
                try:
                    return self._send(200, gw.unsuspend(str(body.get("person", "")), person))
                except core.NotApproved as e:
                    return self._send(errors.http("CONFLICT"), errors.body("CONFLICT", str(e)))
            try:
                op, unit, params, upstream_path, clean = _parse(gw, parts, body)
            except Refused as e:
                return self._send(e.status, e.body)
            except (KeyError, TypeError, ValueError) as e:
                return self._send(errors.http("BAD_REQUEST"), errors.body("BAD_REQUEST", f"malformed request: {e}"))

            def apply():
                status, r = gw._up("POST", upstream_path, clean)
                if status != 200:
                    raise Refused(errors.http("UPSTREAM"), errors.body("UPSTREAM", "supervisor refused", upstream=r))
                return r

            try:
                d, result = gw.guarded(person, op, unit, params, apply)
            except Refused as e:
                return self._send(e.status, e.body)
            out = client_view(d)
            if d.verdict == "ALLOW":
                return self._send(200, {**out, "result": result})
            return self._send(202, out) if d.verdict == "HOLD" else self._send(errors.http("REFUSED"), {**out, "code": "REFUSED"})

    return H


def client_view(d: core.Decision) -> dict:
    """What the caller is told. Without an authority path for the change, the caller learns the verdict and why
    they may not make it, but not what is in the unit, its limits or how long until harm."""
    out = d.to_dict()
    c5 = next((c for c in d.checks if c.id == "C5"), None)
    if c5 is None or c5.outcome == "GREEN":
        return out
    return {**out, "headline": f"C5 Authority path: {c5.reason}",
            "checks": [{"id": c.id, "name": c.name, "outcome": c.outcome,
                        "reason": c.reason if c.id == "C5" else "withheld", "paths": c.paths if c.id == "C5" else []}
                       for c in d.checks],
            "findings": [], "allowed": {}, "time_to_harm": [],
            "withheld": "no authority path for this change, so the unit's contents, limits and time to harm are not shown"}


WITHHELD = "withheld: no authority path at this site, so contents, limits and time to harm are not shown"


def withheld_view(d: core.Decision) -> dict:
    """A decision as listed to a person with no authority path at the site: the verdict and the check outcomes,
    but none of the evidence (the unit's contents, its limits, time to harm, or anyone's authority paths)."""
    return {**d.to_dict(), "headline": WITHHELD,
            "checks": [{"id": c.id, "name": c.name, "outcome": c.outcome, "reason": "withheld", "paths": []}
                       for c in d.checks],
            "findings": [], "allowed": {}, "time_to_harm": [], "withheld": WITHHELD}


READS = {("api", "units"), ("api", "history"), ("api", "events"), ("api", "notify"), ("api", "users")}


def _known_read(gw: SiteGateway, path: str) -> bool:
    """The supervisor reads the gateway forwards: exact paths, no query string (planted bugs P01, P09)."""
    if "?" in path or "#" in path:
        return False
    parts = tuple(path.strip("/").split("/"))
    return parts in READS or (len(parts) == 3 and parts[:2] == ("api", "units") and parts[2] in gw.address_of)


def _num(v) -> float:
    if isinstance(v, bool):
        return float(v)
    if not isinstance(v, (int, float)):
        raise ValueError(f"{v!r} is not a number")
    if not math.isfinite(v):                  # Python's json accepts NaN and Infinity; a controller must never get one
        raise ValueError(f"{v!r} is not a finite number")
    return float(v)


def _parse(gw: SiteGateway, parts: list[str], body: dict):
    """Map a supervisor API call to (operation, unit, params for the graph, upstream path, clean body)."""
    if len(parts) == 4 and parts[:2] == ["api", "units"]:
        unit = parts[2]
        if unit not in gw.address_of:
            raise Refused(404, {"error": f"no unit {unit} behind this gateway"})
        if parts[3] == "defrost":
            return "start_defrost", unit, {}, f"/api/units/{unit}/defrost", {}
        if parts[3] == "params":
            clean = {}
            for name, value in body.items():
                reg = BY_NAME.get(name)
                if reg is None or reg.operation is None or name == "cmd_start_defrost":
                    raise Refused(400, {"error": f"unknown parameter {name}"})
                clean[name] = _num(value)
            ops = {BY_NAME[n].operation for n in clean}
            if len(ops) != 1:
                raise Refused(400, {"error": "send one operation class per request"})
            return ops.pop(), unit, dict(clean), f"/api/units/{unit}/params", clean
    if parts == ["api", "notify"]:
        clean = {}
        if "enabled" in body:
            clean["enabled"] = bool(body["enabled"])
        if "recipients" in body:
            clean["recipients"] = [str(r) for r in body["recipients"]]
        return "set_alarm_notify", None, dict(clean), "/api/notify", clean
    if parts == ["api", "users"]:
        clean = {"user": str(body["user"])}
        if body.get("delete"):
            clean["delete"] = True
        else:
            clean["password"] = str(body["password"])
        return "manage_users", None, {"user": clean["user"], "delete": bool(body.get("delete"))}, "/api/users", clean
    if parts == ["api", "config", "restore"]:
        units = {str(u): {k: _num(v) for k, v in cfg.items() if k in BY_NAME} for u, cfg in body["units"].items()}
        return ("restore_config", None, {"units": sorted(units), "values": units}, "/api/config/restore",
                {"units": units})
    if parts == ["api", "firmware"]:
        clean = {"version": str(body["version"])}
        return "firmware_update", None, dict(clean), "/api/firmware", clean
    if parts == ["api", "history", "clear"]:
        return "clear_history", None, {}, "/api/history/clear", {}
    if parts == ["api", "debug", "modbus"]:
        clean = {k: int(body[k]) for k in ("unit", "register", "value")}
        return "debug_modbus_tool", None, dict(clean), "/api/debug/modbus", clean
    raise Refused(404, {"error": "not found"})


class Gateway:
    """One SiteGateway per emulated site, sharing a single graph worker."""

    def __init__(self, fleet, worker: GraphWorker, passwords: dict[str, str], devices: dict, **kw):
        self.sites = {}
        self.accounts = kw.pop("accounts", None) or Accounts(passwords)     # shared: probing one store suspends everywhere
        self.lock = threading.RLock()       # shared: one graph revision, so one decide -> apply -> record at a time
        for sid, site in fleet.sites.items():
            user, pw = next(iter(devices[sid]["supervisor"]["users"].items()))
            self.sites[sid] = SiteGateway(sid, site.urls, (user, pw), worker, passwords, accounts=self.accounts,
                                          change_lock=self.lock, **kw)

    def start(self) -> "Gateway":
        for g in self.sites.values():
            g.start()
        return self

    def stop(self) -> None:
        for g in self.sites.values():
            g.stop()

    def set_failsafe(self, reason: str) -> None:
        """Fail closed at every site: nothing is judged or applied until a person clears it."""
        for g in self.sites.values():
            g.failsafe = reason

    def clear_failsafe(self) -> None:
        for g in self.sites.values():
            g.failsafe = None

    def __enter__(self):
        return self.start()

    def __exit__(self, *exc):
        self.stop()
