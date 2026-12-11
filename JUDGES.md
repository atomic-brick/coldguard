# ColdGuard for judges: clone to "why was unit 7 blocked?" in under 5 minutes

Nothing to install except Python 3.9+ and one pip package (`relate-db==1.5.0`). No Docker, no hardware,
no API keys, no network access. The fleet (11 controllers at 3 sites) is emulated on localhost.

## 1. Install (about 1 min)

Windows (PowerShell):

```
cd $HOME
git clone https://github.com/atomic-brick/coldguard
cd coldguard
python -m venv .venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned -Force
.venv\Scripts\activate
pip install -e .
```

macOS / Linux (on Ubuntu or Debian, first `sudo apt install git python3-venv`):

```
git clone https://github.com/atomic-brick/coldguard
cd coldguard
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
```

If PowerShell says "running scripts is disabled", see "If something goes wrong" under
[Setup and run](README.md#setup-and-run) in the README.

## 2. Check this machine (about 5 s)

```
python -m coldguard precheck
```

Besides the basics, precheck proves each claim we make about Relate on your machine:

| Check | What it shows |
|---|---|
| dry run + path pattern | a write is visible inside a transaction and gone after rollback (that is how every change is judged before it happens); `-[:ROUTES_TO]->+` finds the network route around the gateway |
| directory store, 2 processes | a second process reads the live store while the gateway writes it |
| `.rl` lock | a single-file store is locked while written (Relate issue #1137), which is why the live store is a directory |
| read-only leaves `.rl` intact | `data/fleet.rl` is byte-identical after a read-only open |
| read-only MCP (optional) | `relate serve --mcp stdio --read-only` exposes only `read_cypher`/`get_schema` and refuses a `CREATE` |
| audit chains | every scene's decision log recomputes from its key (after you run the scenes) |

The two optional rows need the Relate CLI on PATH. Everything else runs without it.

## 3. The demo (about 20 s)

```
python -m coldguard demo
```

It builds the graph, starts the emulated fleet and the gateway, then runs every scene. The key moment:
a stolen contractor login, inside the maintenance window, sets unit U07 to 20°C. The controller would accept
it. ColdGuard blocks it because of what is *inside* U07.

### In the browser (no install)

```
python -m coldguard web          # then open http://127.0.0.1:8000/
```

The same page is live at https://atomic-brick.github.io/coldguard/. The fleet graph loads into Relate's
WebAssembly build (`@relate/relate-wasm` 1.5.0) in the tab, in under a second, and the setpoint rules run there
on the decision core's own Cypher.

- **Top: the two attacked sites in 3D** (three.js). Pick the Rennes blood bank or the Leeds supermarket and run
  its attack with ColdGuard on or off. Rennes is decided live in the tab (BLOCK). Leeds, the 4G-modem bypass,
  replays the watchdog's REVERT, REVERT, ESCALATE as recorded from the Python core by `tools/build_web.py`, since
  the watchdog doesn't run in the browser. Under the room, each check's graph path is drawn node by node; click
  any fridge, rack or label to query the graph live. "What's real here?" lists what is real and what is made up
  for the site you picked.
- **Below:** buttons replay the attack, the ablation and the restock; any person, unit and setpoint can be
  tried; an "Ask the graph" box runs read queries.

`tools/web_parity.mjs` checks the browser's verdicts against the Python core: same verdict, check outcomes, paths
and allowed range in all 605 cases (every unit, 11 setpoints, 5 people). Not in the browser: the thermal model
(time to harm is shown as recorded from the Python core), fleet correlation, the gateway and the watchdog.
`?recorded` shows only the recorded verdicts, which is also what appears if WebAssembly can't start.
Tested in Chromium (desktop and phone width, light and dark; the 3D view at desktop and phone width).

## 4. Ask why (about 2 s)

```
python -m coldguard why U07
```

```
[attack] EV-000001  BLOCK  set_setpoint {"setpoint_c": 20.0} by P4
    setpoint 20°C is outside 3..5°C allowed for Red cell concentrate in U07 today; harm in 95 min
    ok  C5  valid authority path            P4 -> contractor -> H1
    ok  C4  inside maintenance window W-H1
    RED C1  ...                             U07 -> B17 -> Red cell concentrate -> blood_red_cells -> edqm_rbc -> FR
    allowed setpoint today: 3..5°C
    time to harm: B17 Red cell concentrate after 95 min, EUR 8,400
    audit: entry 1, hash a77cd327…
```

The authority check passes and the window check passes: a conventional guard would let this through.
The red line is a path through the graph from the unit to the blood regulation that limits it.
Restock U07 with drinks and, once a second person confirms the red cells have left, the same 20°C change is
allowed (`python -m coldguard scene restock`).

## 5. Everything else, one command each

| Command | Shows | Code |
|---|---|---|
| `python -m coldguard scene attack` | stolen login, 20°C BLOCK, 50°C at the controller's ceiling BLOCK | `coldguard/decide.py` |
| `python tools/run_outside.py` | 20 cases written by a different vendor's AI model, sealed with our predictions before the run: 7 of 8 harmful stopped, 19 of 20 predictions right as sealed (18 of 20 on today's code: the gap it found, OUT-15, is now held) ([EVALUATION.md](docs/EVALUATION.md#outside-set-20-cases-by-a-different-vendors-ai-model-dec-10)) | `eval/outside/` |
| `python tools/run_outside.py --set outside2` | 20 more GPT-6 cases aimed at shared racks and spread changes, sealed the same way: all 60 predictions right; the rack edges changed no outcome and the fleet check wrongly blocked one routine change ([EVALUATION.md](docs/EVALUATION.md#second-outside-set-rack-and-spread-cases-dec-10)) | `eval/outside2/` |
| `python tools/run_outside.py --set outside3` | the same brief given to Gemini, sealed the same way: 4 of 6 harmful stopped (as the fixed-range baseline) with EUR 2,340 lost against its 9,320; 17 of 20 predictions right as sealed; a gap it found, repeated short excursions not adding up, since fixed (5 of 7 stopped for both on today's code) ([EVALUATION.md](docs/EVALUATION.md#third-outside-set-the-same-brief-by-gemini-dec-10)) | `eval/outside3/` |
| `python -m coldguard graph-value` | each relationship at work: one change per check, judged with the whole graph and without one relationship; all 9 verdicts change ([GRAPH_VALUE.md](docs/GRAPH_VALUE.md)) | `coldguard/graphvalue.py` |
| `python -m coldguard scene ablation` | the same attack with the contents check switched off: ALLOW. The graph is what stops it | `decide.py` (`ablate=`) |
| `python -m coldguard scene restock` | the limit moves with the stock | `decide.py` `restock` |
| `python -m coldguard scene bypass` | a change made around the gateway is reverted; the watchdog escalates and stops fighting after repeated reverts | `coldguard/watchdog.py` |
| `python -m coldguard scene lying` | compromised firmware reports 4°C; an independent sensor reads 7°C; flagged | `watchdog.py` |
| `python -m coldguard scene approvals` | a HOLD approved by someone else; break-glass needs a reason and two approvers with disjoint authority paths, and never supplies authority the requester lacks | `decide.py` `approve` |
| `python -m coldguard scene demand-response` | optional, experimental: a scripted demand-response service (no AI) acting for store manager P2 raises case setpoints. It reads a limits-only store over read-only MCP; milk 5°C is blocked and it backs off to 4°C; a defrost it wasn't delegated is blocked; outside the window it is held; after its delegation expires it is blocked | `coldguard/scenes.py` `demand_response`, `coldguard/agent.py` |
| `python -m coldguard scene guard-update` | ColdGuard's own release 1.1 drops the shared-rack check: held, with the exposed batches listed; a broken 1.2 fails its self-test and rolls back | `coldguard/guardupdate.py` |
| `python -m coldguard scene failsafe` | the graph hangs, the heartbeat misses, every gateway refuses with 503 until a person clears it | `coldguard/selfwatch.py` |
| `python -m coldguard scene openplc` | optional, needs OpenPLC ([plc/README.md](plc/README.md)): U07 runs on a real OpenPLC Runtime v3 with our Structured Text program; the stolen-login 20°C is blocked, a lab change lands in the PLC, and 20°C written straight to the PLC's Modbus port is reverted by the watchdog | `plc/refrigeration.st`, `coldguard/sim/plc.py` |
| `python -m coldguard triage` | which supervisor to fix first (exposure × what sits behind it) | `coldguard/fleetchecks.py` |
| `python -m coldguard update-gate examples/update_defrost_2.1.json` | a correctly signed vendor update blocked because it would harm plasma at one site | `fleetchecks.py` |
| `python -m coldguard update-gate examples/update_firmware_2.2.json` | staged rollout: skipping the canary is blocked | `fleetchecks.py` |
| `python -m coldguard update-gate examples/update_tampered_2.3.json` | a published version from a valid signer, but the image hash is wrong: blocked | `fleetchecks.py` |
| `python -m coldguard update-gate examples/update_xr60_1.1.json` | a single-bank controller would have no fallback image after the update: held | `fleetchecks.py` |
| `python -m coldguard policy-check examples/policy_weakened.cypher` | a policy edit that quietly weakens two protections | `fleetchecks.py` |
| `python -m coldguard build-fleet --fleet data/fleet/demo.json --out runtime/mygraph` | loading a fleet from a file: it checks every reference, builds the graph and lists what ColdGuard can't protect yet (README, "Use it on your own fleet") | `onboard.py`, `data/fleet/`, `data/rules/` |
| `python -m coldguard verify-audit` | recomputes every decision log from its key; an edited or deleted entry breaks it | `coldguard/audit.py` |
| `python -m coldguard aggregate` | merges every site store into one fleet view (Relate has no Relate-to-Relate sync, so this is our merge job) | `coldguard/aggregate.py` |
| `python -m coldguard mcp-config` | a config to point your own MCP client (Claude Desktop, etc.) at the graph, read-only | `cli.py` |
| `python -m coldguard planted` | about 5 min: 11 flaws planted in our own emulator, each attacked with no guard, through the gateway, and around it. All 11 work with no guard, 10 are stopped at the gateway, and the misses are listed ([docs/PLANTED.md](docs/PLANTED.md)) | `coldguard/planted.py`, `coldguard/sim/planted.py` |
| `python examples/water/water.py` | the same idea on a water plant: a chlorine pump rate that is fine by day is 2× the legal limit at night-time flow; a fixed pump range allows all four changes, the graph blocks three | `examples/water/` |
| `python -m coldguard reproduce` | about 15 min: reruns the evaluation, the 609-decision grid and the planted-bug matrix and prints MATCH/MISMATCH against the committed results (`--quick`: 1 min) | `coldguard/reproduce.py` |
| `python tools/validate_thermal.py` | seconds: the blood-fridge thermal model against a published NIST measurement of fridges with their power cut; it crosses 8 °C inside the measured range ([docs/VALIDATION.md](docs/VALIDATION.md)) | `tools/validate_thermal.py`, `tests/test_validation.py` |
| `python tools/mutate.py` | about 1.5 h: 48 deliberate faults in the decision core; 46 caught, 2 equivalent; which source catches each ([docs/MUTATION.md](docs/MUTATION.md)) | `tools/mutate.py` |

`update-gate` and `policy-check` exit 0 for ALLOW, 3 for HOLD and 6 for BLOCK (6 is Relate's validation_error;
3 is unused by Relate). Gateway refusals carry the same names in a `code` field (`coldguard/errors.py`).

## Where Relate does the work

- The graph: `data/fleet.rl` (single file, committed, 154 nodes / 260 relationships) and
  `web/fleet_seed.cypher` (the same graph as Cypher). Built by `coldguard/fleet.py`.
- Every decision is Cypher over that graph: `coldguard/decide.py` (queries `Q_*` at the top).
- Every change is first applied inside a transaction, judged, then rolled back: `decide.py` `decide()`.
- The decision record lives in the graph: `(:Evaluation)-[:OF]->(:Change)-[:ON]->(:Unit)`,
  `(:Evaluation)-[:CITES]->(evidence)`, `(:Approval)`, `(:Incident)`.
- One thread owns each connection (Relate connections are thread-affine): `coldguard/graphworker.py`.
- Every Relate release, 1.0.0 to 1.5.0, gives the same 609 decisions, evaluation and tests; issue #1137
  reproduces on all of them: [docs/RELATE_VERSIONS.md](docs/RELATE_VERSIONS.md) (`tools/relate_versions.py`).

## Is this CPAC?

No. CPAC (ACSAC 2016) protects the plant; ColdGuard protects what is inside it, with limits that come from the
live graph. Plain-language comparison: [docs/RELATED_WORK.md](docs/RELATED_WORK.md).

## Safety note

Every attack is reproduced only against our own emulators on localhost. No real device is scanned or touched,
and there is no exploit code for any vendor product.
