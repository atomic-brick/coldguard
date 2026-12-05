# Day 3 results (Dec 5, 2026)

**Tripwire met.** All requests below go over real HTTP through the ColdGuard gateway to the emulated fleet.
Run them with `python -m coldguard scene`, or see them at the end of `python -m coldguard demo`.

| Scene | Request | Verdict | Why |
|---|---|---|---|
| Key scene | Contractor P4's stolen, valid login, Thu 07:30 (inside the window): U07 setpoint 20°C | **BLOCK** (HTTP 403) | C5 authority ✅, C4 window ✅, C1 ❌: `U07 → B17 → Red cell concentrate → blood_red_cells → edqm_rbc`. Allowed 3–5°C today. B17 leaves 2–6°C after 36 min, harmed after 95 min (€8,400). Device unchanged. |
| Ceiling | Same login: U07 setpoint 50°C | **BLOCK** | Ring 2: at the EKC 202's own ceiling. Needs no graph. |
| Ablation | The 20°C request with every `Unit-[:HOLDS]->Batch` edge hidden | **ALLOW** (applied) | Authority, window and controller range all pass. Only the contents knew. |
| Restock | Lab manager P3: U07 setpoint 12°C, holding red cells | **BLOCK** | C1, allowed 3–5°C |
| | Red cells move out, 900 canned drinks move in (recorded as a change) | | |
| | Same person, same request | **ALLOW** (applied) | `U07 → B22 → Canned drinks → beverages → quality_beverages`, allowed 1–24°C. No policy edit. |

## What was built
| Piece | File |
|---|---|
| Decision core: ring 2 (allow-list, field ranges, ceiling), C1 contents, C2 shared rack, C3 simultaneity, C4 window, C5 authority (with delegation expiry and per-person site scope), alarm integrity, C9 bypass finding. Dry run inside a rolled-back transaction. Verdict, status, evidence paths, allowed range, time-to-harm. Revision-guarded `record()`. `restock()`. | `coldguard/decide.py` |
| Allowed setpoint range and time-to-harm (same thermal model and controller logic as the emulator) | `coldguard/harm.py` |
| Gateway per site: supervisor JSON API and Modbus/TCP. Authenticates people, rebuilds clean requests, never forwards raw bytes, never writes passwords to the graph. 403 BLOCK / 202 HOLD / 200 ALLOW; Modbus exception 01 on refusal. | `coldguard/gateway.py` |
| Single graph thread (Relate connections are thread-affine, so every graph read and write goes through one queue) | `coldguard/graphworker.py` |
| Scenes and CLI (`scene attack|ablation|restock`) | `coldguard/scenes.py`, `coldguard/cli.py` |

Every decision is written to the graph as `(:Evaluation)-[:OF]->(:Change)-[:BY]->(:Person)`, `(:Change)-[:ON]->(:Unit)`,
and `(:Evaluation)-[:CITES]->` every node on its evidence paths. Day 4's `why` reads these.

## Tests: 68 passing
New: 23 decision-core tests (`test_decide.py`) and 10 gateway end-to-end tests (`test_gateway.py`, including the
tripwire and the restock scene).

## Design decisions made today (and why)
- **Tripwire uses 20°C, not 50°C.** 50°C is the EKC 202's own ceiling, so ring 2 blocks it with or without the graph.
  The ablation would then prove nothing. 20°C is below every ceiling: only the contents can refuse it.
- **C1 judges the difference a change makes.** The benchmark's lumped goods respond in about 11 min, far faster than
  real product cores (research notes). In absolute terms, a *routine* freezer defrost then "harms" frozen peas in 17 min.
  So for defrost and termination changes, C1 runs the model twice, with the current settings and with the proposed ones.
  It counts only harm the change adds: harm the baseline doesn't reach, or a peak more than 1°C hotter. A setpoint
  outside the allowed range is certain harm and blocked directly. A test checks that a routine freezer defrost is ALLOWed.
- **Predicted harm → BLOCK, not HOLD.** A held change is never applied, so the "review time vs time-to-harm" margin
  doesn't apply at the gateway; no reviewer should approve a change the model says ruins stock. HOLD is for leaving
  the band within the excursion allowance, outside-window changes, and RED operations that need two approvers (Day 4).
  The margin rule moves to the watchdog, where harm is already underway.
- **Modbus has no login.** Writes through the Modbus gateway are attributed to a configured identity (for example a
  BMS service account). With none configured, they have no authority path and are blocked. Reads pass.
- **Bug found by the tests:** an unknown unit crashed the decision; it now returns INCOMPLETE / HOLD.

## Known limits (go in the README)
- Time-to-harm starts from steady state at the unit's current setpoint, not from measured product temperature (the watchdog adds observations on Day 4).
- C2 fires only when a neighbour on the same rack is already in defrost or alarm. Rack-level thermal coupling is not modelled.
- HOLDs are recorded but there is no approval flow yet (two independent approvers is Day 4).
