# Day 4 results (Dec 5, 2026)

**Tripwire met.** [JUDGES.md](../JUDGES.md) goes from clone to "why was unit 7 blocked?" in five commands:
about 1 min to install, 5 s for `precheck`, 20 s for `demo`, 2 s for `why U07`. Everything runs on localhost
against emulated controllers.

## Scenes (all through the real gateway, over HTTP and Modbus/TCP)

| Scene | What happens | Outcome |
|---|---|---|
| bypass | Attacker uses the cellular-modem route around the gateway (found by C9: `-[:ROUTES_TO]->+`) to set U05 to 25°C, alarm off | REVERT; ESCALATE (excursion on the milk); REVERT; ESCALATE "not fighting it": U05 put in the `safe` state, after which the gateway holds every change to it (C10). U05, U06, U10 reported as having no independent sensor |
| lying | Malicious firmware sets U07 to 20°C inside, keeps reporting 4°C | Excursion ESCALATE from the independent sensor, then denial-of-view ESCALATE: "controller reports 4.0°C but independent sensor reads 7.0°C" |
| approvals | Sunday 02:00 HOLD; P3 tries to approve their own request; P5 approves | Self-approval refused; APPROVED via P5's own authority path |
| | Break-glass to 12°C over a BLOCK | No reason: refused. P5 + P4 with disjoint authority paths: BREAK_GLASS applied, controller at 12°C |
| agent | AI ops agent A1 (acts for P3: set_setpoint, start_defrost, until 2026-12-31) reads U07's limits over **read-only MCP** | 6°C BLOCK → reads allowed range from the verdict → 5°C ALLOW → alarm delay BLOCK (not delegated) → 2027-01-05 BLOCK (delegation expired) |

## Fleet commands

| Command | Result |
|---|---|
| `triage` | S1 (cellular modem route + default credentials), S2, H1 |
| `update-gate examples/update_defrost_2.1.json` | BLOCK: correctly signed by the vendor, but harms plasma in U09 |
| `update-gate examples/update_firmware_2.2.json` | 5pct before canary BLOCK; canary ALLOW; then 5pct ALLOW |
| `policy-check examples/policy_weakened.cypher` | HOLD: `set_alarm_limits` RED→AMBER, `edqm_rbc.max_c` 6→10. Same file unchanged: ALLOW |
| `verify-audit` | 7/7 scene chains recompute from key_0 |
| `aggregate` | 7 site stores merged into one fleet store, idempotent |
| `mcp-config` | config for any MCP client, read-only |

## `precheck` now proves the Relate claims (5 s)

Dry run (write visible inside the transaction, gone after rollback) and the quantified path pattern; a second
process reading the directory store while it is written; the `.rl` lock (issue #1137); a read-only open leaving
`data/fleet.rl` byte-identical; the read-only MCP server refusing a `CREATE` (optional, needs the CLI); audit chains.

## What was built
| Piece | File |
|---|---|
| C6 fleet correlation (same change at ≥3 units in 30 min → BLOCK + Incident), C10 state transitions and `safe` state, agent authority through `ACTS_FOR {until, ops}`, approvals with disjoint paths and break-glass | `coldguard/decide.py`, `coldguard/gateway.py` |
| Keyed forward-evolving audit chain, checkpoints outside the store, `verify` | `coldguard/audit.py` |
| Watchdog: baseline, drift REVERT/ESCALATE (max 2 reverts in 30 min), denial of view, CUSUM slow drift, excursions, compressor restart delay | `coldguard/watchdog.py` |
| C7 update gate with blast radius and staged rollout, C8 triage, C11 policy weakening | `coldguard/fleetchecks.py` |
| Read-only MCP client and the scripted agent | `coldguard/agent.py` |
| Fleet aggregator (Relate has no Relate-to-Relate sync) | `coldguard/aggregate.py` |
| `why`, `triage`, `update-gate`, `policy-check`, `verify-audit`, `mcp-config`, `aggregate`, extended `precheck` | `coldguard/cli.py` |
| Judges' tour | `JUDGES.md` |

## Deviations from the plan
- **Restart delay** is a floor, not a timer: the watchdog sets the controller's own minimum compressor off time
  to 5 min at baseline (our engineering choice; the emulated EKC 202 defaults to 0, the XR60CX to 1), ring 2 refuses to lower it,
  and a revert writes it first. The controller itself then can't short-cycle, whatever is written later.
- **The agent never needs an LLM or API key.** If the Relate CLI is missing it reads through a read-only Python
  connection instead of MCP and says so.
- **Graph grew to 135 nodes / 197 relationships** (Agent A1 added). `data/fleet.rl`, `web/fleet_seed.cypher`
  and `data/devices.json` were rebuilt.
- `why` exits quietly when its output is piped into `head` and closed early.

## Tests: 94 passing
New: 26 tests in `tests/test_day4.py`: C6 and its window, C10 safe state, agent delegation (path, op list, expiry),
approvals (self, agent, duplicate, reason, disjoint paths), audit chain (verify, edited entry, deleted entries,
a stolen current key can't rewrite history), CUSUM, C7/C8/C11, the restart delay, and the bypass, lying,
approvals, agent, verify-audit, aggregate and `why` paths end to end. Full suite runs with unhandled thread
exceptions as errors.
