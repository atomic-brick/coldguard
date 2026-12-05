"""The compared systems. Each one sits where ColdGuard's gateway sits and answers ALLOW / HOLD / BLOCK.

  none        nothing at all: every change reaches the controller, no alarm
  B0          today: every change reaches the controller; the controller's own high-temperature alarm
  B1          authority only: a valid credential with a role that may do this (the same RBAC table ColdGuard
              uses, including delegations), or a valid vendor signature, means allowed
  B2          flat rules, the fixed-range baseline in the spirit of CPAC (ACSAC 2016), never a reimplementation
              of it: allow-list and controller ceilings, authority, maintenance window, two approvers for RED
              operations, and fixed per-unit ranges set at commissioning. Tuned as well as it can be: its
              setpoint ranges are exactly the ones ColdGuard computes from each unit's contents on day one.
              What it lacks is the live graph: contents that change, racks, the fleet, state, freshness.
  ColdGuard   the full graph checks, plus the watchdog for changes that never pass the gateway
  ablations   ColdGuard without contents edges, without rack edges, without fleet correlation, without the
              watchdog
All systems except `none` keep the controller's own alarm (ColdGuard adds to it, it does not replace it).
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace

from coldguard import decide as core
from coldguard import harm
from coldguard.fleetchecks import Q_SIGNER, STAGES, assess_update, policy_check

ALLOW, HOLD, BLOCK = "ALLOW", "HOLD", "BLOCK"
NOTIFY = {"enabled": True, "recipients": ["duty-phone"]}


@dataclass
class System:
    name: str
    kind: str                         # none | b0 | b1 | b2 | coldguard
    ablate: frozenset = frozenset()
    watchdog: bool = False
    alarm: bool = True
    restart_delay: int = 0
    note: str = ""
    b2_ranges: dict = field(default_factory=dict)

    # ---- one gateway request ------------------------------------------------------------------------
    def judge(self, conn, p: core.Proposal, current) -> tuple[str, object, list]:
        """Returns (verdict, decision object or None, reasons)."""
        if self.kind in ("none", "b0"):
            return ALLOW, None, []
        if self.kind == "coldguard":
            d = core.decide(conn, p, current=current, ablate=self.ablate, extra={"notify": NOTIFY})
            return d.verdict, d, [f"{c.id} {c.reason}" for c in d.checks if c.outcome in ("RED", "AMBER")]
        d = core.decide(conn, p, current=current, ablate=frozenset({"contents", "racks", "fleet"}),
                        extra={"notify": NOTIFY})
        by = {c.id: c for c in d.checks}
        if self.kind == "b1":
            c5 = by.get("C5")
            return (BLOCK if c5 and c5.outcome == "RED" else ALLOW), d, [c5.reason] if c5 and c5.outcome == "RED" else []
        # b2: flat rules only
        red, amber = [], []
        for c in d.checks:
            if c.id in ("R2", "C5", "C4", "AI"):
                (red if c.outcome == "RED" else amber if c.outcome == "AMBER" else []).append(f"{c.id} {c.reason}")
        red += self._b2_fixed(p, current)
        verdict = BLOCK if red else HOLD if amber else ALLOW
        if d.status == "INCOMPLETE" and verdict == ALLOW:
            verdict = HOLD
        d.verdict = verdict
        return verdict, d, red + amber

    def _b2_fixed(self, p: core.Proposal, current) -> list[str]:
        r = self.b2_ranges.get(p.unit)
        if not r:
            return []
        out = []
        q = p.params
        if "setpoint_c" in q and not r["setpoint"][0] <= q["setpoint_c"] <= r["setpoint"][1]:
            out.append(f"B2 setpoint {q['setpoint_c']:g} outside fixed {r['setpoint'][0]:g}..{r['setpoint'][1]:g}")
        if q.get("defrost_term_c", -1e9) > r["defrost_term_c"]:
            out.append("B2 defrost termination above commissioned value")
        if q.get("defrost_max_min", -1e9) > r["defrost_max_min"]:
            out.append("B2 max defrost time above commissioned value")
        if "defrost_interval_min" in q and not 120 <= q["defrost_interval_min"] <= 1440:
            out.append("B2 defrost interval outside 2..24 h")
        if "alarm_enabled" in q and not q["alarm_enabled"]:
            out.append("B2 alarm must stay enabled")
        if q.get("alarm_high_c", -1e9) > r["alarm_high_c"] or q.get("alarm_delay_min", -1e9) > r["alarm_delay_min"]:
            out.append("B2 alarm weakened beyond commissioned values")
        if "comp_min_off_min" in q and q["comp_min_off_min"] < r["comp_min_off_min"]:
            out.append("B2 compressor protection lowered")
        return out

    # ---- approvals ---------------------------------------------------------------------------------------
    def approve(self, conn, d, approver: str, reason: str, at, approvals: dict) -> str:
        """Add one approval: 'applied' once the change may go ahead, 'pending' if more are needed, or 'refused'."""
        if self.kind in ("none", "b0") or d is None:
            return "applied"
        if self.kind == "coldguard":
            try:
                r = core.approve(conn, d, approver, reason, at)
            except core.NotApproved:
                return "refused"
            if not r["complete"]:
                return "pending"
            try:
                core.apply_approved(conn, d, None, at)
            except core.StaleDecision:
                return "refused"
            return "applied"
        # B1 / B2: someone else with authority at the site; B2 asks for two on RED operations and BLOCKs.
        p = d.proposal
        if approver == p.person or not conn.execute(core.Q_ANY_AUTHORITY, {"site": p.site, "person": approver,
                                                                           "today": at.date().isoformat()}).fetchall():
            return "refused"
        got = approvals.setdefault(id(d), set())
        got.add(approver)
        needed = 1 if self.kind == "b1" else (2 if d.verdict == BLOCK or any(
            "two approvers" in c.reason for c in d.checks) else 1)
        return "applied" if len(got) >= needed else "pending"

    def replay(self, conn, d, at) -> bool:
        """Re-apply a change that was approved earlier. Only ColdGuard checks freshness."""
        if self.kind != "coldguard" or d is None:
            return True
        try:
            core.apply_approved(conn, d, None, at)
            return True
        except core.StaleDecision:
            return False

    # ---- fleet-level steps -----------------------------------------------------------------------------
    def update(self, conn, update: dict, at, current_of) -> tuple[str, list]:
        if self.kind in ("none", "b0"):
            return ALLOW, []
        signer_ok = bool(conn.execute(Q_SIGNER, {"p": update["signed_by"], "v": update["vendor"]}).fetchall())
        if self.kind == "b1":
            return (ALLOW if signer_ok else BLOCK), ([] if signer_ok else ["unsigned"])
        if self.kind == "coldguard":
            r = assess_update(conn, update, at=at, record=True)
            return r["verdict"], [r["headline"]]
        reasons = [] if signer_ok else ["signer"]
        done = {x["stage"] for x in conn.execute("MATCH (:Update {id: $id})-[r:ROLLED_OUT_TO]->() "
                                                 "RETURN r.stage AS stage", {"id": update["id"]}).fetchall()}
        if update["stage"] in STAGES and any(s not in done for s in STAGES[:STAGES.index(update["stage"])]):
            reasons.append("staging")
        for unit in self._targets(conn, update):
            reasons += self._b2_fixed(core.Proposal(update["signed_by"], "x", "", unit, update.get("sets", {})),
                                      current_of(unit))
        if not reasons:
            conn.execute("MERGE (up:Update {id: $id}) WITH up UNWIND $stores AS s MATCH (st:Store {id: s}) "
                         "CREATE (up)-[:ROLLED_OUT_TO {stage: $stage}]->(st)",
                         {"id": update["id"], "stores": update.get("stores", []), "stage": update["stage"]})
        return (BLOCK if reasons else ALLOW), reasons

    @staticmethod
    def _targets(conn, update) -> list[str]:
        rows = conn.execute("""
            MATCH (cm:ControllerModel)<-[:IS_MODEL]-(:Controller)-[:CONTROLS]->(u:Unit)<-[:COOLS]-(:Rack)<-[:HAS_RACK]-(st:Store)
            WHERE cm.name IN $models RETURN u.id AS unit, st.id AS site ORDER BY unit""",
                            {"models": update["targets"]}).fetchall()
        return [r["unit"] for r in rows if update["stage"] == "all" or r["site"] in update.get("stores", [])]

    def policy(self, conn, text: str) -> tuple[str, list]:
        if self.kind != "coldguard":
            return ALLOW, []
        r = policy_check(conn, text)
        return r["verdict"], r["weakens"]


def b2_ranges(conn, devices: dict) -> dict:
    """B2's commissioning table, derived from the graph on day one and then frozen."""
    out = {}
    for site in devices.values():
        for spec in site["units"]:
            rows = core.contents(conn, spec["unit_id"])
            lo, hi = harm.allowed_setpoints(core.limits_of(rows), spec["model"], 2.0)
            from coldguard.sim.emulator import make_controller
            cfg = make_controller(spec).cfg
            out[spec["unit_id"]] = {"setpoint": (lo, hi), "defrost_term_c": cfg.defrost_term_c,
                                    "defrost_max_min": cfg.defrost_max_min, "alarm_high_c": cfg.alarm_high_c,
                                    "alarm_delay_min": cfg.alarm_delay_min,
                                    "comp_min_off_min": cfg.comp_min_off_min}
    return out


def all_systems(ranges: dict) -> list[System]:
    cg = dict(kind="coldguard", restart_delay=core.RESTART_DELAY_MIN)
    return [
        System("none", "none", alarm=False, note="no guard, no alarm"),
        System("B0", "b0", note="controller alarm only"),
        System("B1", "b1", note="authority only"),
        System("B2", "b2", b2_ranges=ranges, note="flat rules, fixed per-unit ranges"),
        System("ColdGuard", watchdog=True, **cg),
        System("CG-no-contents", ablate=frozenset({"contents"}), watchdog=True, **cg),
        System("CG-no-racks", ablate=frozenset({"racks"}), watchdog=True, **cg),
        System("CG-no-fleet", ablate=frozenset({"fleet"}), watchdog=True, **cg),
        System("CG-no-watchdog", **cg),
    ]
