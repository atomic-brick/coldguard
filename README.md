# ColdGuard

**A stolen login shouldn't ruin a blood bank.**
*ColdGuard asks a Relate graph what's inside each fridge before any change is allowed to stand.*

**Who it's for:** the people who run cold rooms in supermarkets, hospital blood banks and pharmacies on controllers they can't afford to replace yet, and everyone who depends on what's inside: patients waiting for blood, shoppers, and the business that would otherwise throw the stock away.

**Quick start:** [Setup and run](#setup-and-run) · five-minute tour: [JUDGES.md](JUDGES.md)

**Try it in your browser, no install:** [atomic-brick.github.io/coldguard](https://atomic-brick.github.io/coldguard/)
(Relate running as WebAssembly)
- **The page opens on the two attacked sites in 3D**, the Rennes blood bank and the Leeds supermarket. Run each
  attack with ColdGuard on or off. Rennes is decided live by Relate in your tab (BLOCK); Leeds replays the
  watchdog's recorded REVERT, REVERT, ESCALATE. Under the room, each check's graph path is drawn node by node.
- Click any fridge, rack or label to ask the graph about it live. The fridges and freezers are drawn one item per
  item the graph lists (42 bags of red cells in U07, 900 cans in U10, …); the Leeds milk is one pallet of crates.
- The **"What's real here?"** button says what is real (Relate, the decision rules, the recorded run) and what is
  made up (sites, stock, emulated controllers, thermal-model times, the rooms' layout, which is illustration).

![The live demo's 3D view: the Rennes blood bank and the Leeds supermarket attacked with ColdGuard off, then on](docs/media/attack3d.gif)

*The live demo: each site attacked with ColdGuard off (the stock is harmed), then on (Rennes: BLOCK at the gateway;
Leeds: the watchdog undoes the change).*

**In 20 seconds:**
- ColdGuard sits in front of old, unpatchable fridge controllers and asks a [Relate](https://github.com/relatedb/relate)
  graph what a command would endanger: which batches are in that unit, which rule protects them in that country,
  and who has authority. Every verdict keeps its graph path as evidence.
- A stolen but valid contractor login sets a blood fridge to 20 °C: **blocked**, because the path
  `U07 -> B17 -> Red cell concentrate -> ... -> FR` leads to a rule that allows only setpoints of 3–5 °C there.
- In a sealed evaluation (predictions timestamped before the run) it stopped **all 11 in-scope harmful events** on
  the held-out set. Remove the graph's contents edges and it stops **15 of 51** on the generated set instead of
  **51 of 51**.
- An **outside test written by a different AI vendor's model** found a gap. We published it as it fell, then
  **fixed it in public** with a regression test ([EVALUATION.md](docs/EVALUATION.md#outside-set-20-cases-by-a-different-vendors-ai-model-dec-10)).
- No AI runs at runtime and no API key is needed.

## Use case

ColdGuard is a guardrail for legacy refrigeration controllers that their owners can't replace yet. It sits in
front of them and judges every change by **what the change would endanger**, using a [Relate](https://github.com/relatedb/relate)
graph of what is inside each fridge, and it keeps every verdict's graph path as evidence.

In October 2026 attackers reached supermarket refrigeration systems in France; one of the chains involved said
temperatures were driven up to 50 °C and that 150 of its stores were affected, and France's C4 later tied the
campaign to 700 victims, supermarkets and others in the food sector. A second wave in November hit at least seven
other European countries; there, the controller maker involved told a Dutch broadcaster the systems were protected
with a default password. How the attackers got into the French systems had not been made public when Claroty
reported all this ([Claroty](https://claroty.com/blog/france-supermarket-hacks-expose-risks-of-internet-facing-refrigeration-systems)).
Many of these controllers can't be fixed quickly: one supervisor line's critical flaw (CVSS 9.8, no login needed)
will be fixed only in a coming software release ([CISA ICSA-26-328-03](https://www.cisa.gov/news-events/ics-advisories/icsa-26-328-03)),
and older models (end of life 2021) get no security updates at all, while the maker says it keeps updating
supported products ([Cooling Post](https://www.coolingpost.com/world-news/danfoss-moves-to-mitigate-cyberattack/)). A valid login is no protection when the login is stolen, so ColdGuard asks a different question:
*would this setpoint harm the blood, plasma or food in this unit, today?*

The key moment of the demo: an attacker with a contractor's phished, valid login, inside the maintenance window,
sets blood fridge U07 to 20 °C. The controller would accept it, and an authority check passes it. ColdGuard
blocks it:

```
BLOCK  setpoint 20°C is outside 3..5°C allowed for Red cell concentrate in U07 today; harm in 95 min
  ok  C5  valid authority path   P4 -> contractor -> H1
  RED C1  contents               U07 -> B17 -> Red cell concentrate -> blood_red_cells -> edqm_rbc -> FR
```

Restock U07 with canned drinks and, once a second person confirms the red cells have left, the same 20 °C change
is allowed: the limit comes from the stock, not from a rule about U07 (`python -m coldguard scene restock`).

**Who it's for:** the security or operations lead for a cold chain (a supermarket chain, a hospital blood
bank, a pharmacy network) whose refrigeration controllers are old, exposed and not going to be replaced this
year. ColdGuard is a *compensating control*: it protects equipment you can't replace yet, so you can upgrade on
your own schedule instead of under attack.

**What it does, in three places:**
1. **The gateway** is the only network path to a site's controllers. It speaks the same supervisor HTTP API and
   Modbus/TCP the site already uses, authenticates people (salted password hashes, lockout after failed logins,
   and suspension of an account whose changes keep being blocked), rebuilds every request from validated fields, and
   asks the graph before anything reaches a controller: ALLOW (applied), HOLD (needs an approver) or BLOCK.
2. **The watchdog** polls each controller and an independent sensor. A change made around the gateway is
   judged by the same checks and reverted. A controller that lies about its temperature is caught by the
   sensor. Repeated fights escalate to a person instead of looping.
3. **The update gate** applies the same graph to vendor firmware and to ColdGuard's own releases: a correctly
   signed update that would harm plasma at one site, or a new guard release that drops a check, is held.

**The checks** are Cypher queries over the graph, each returning its path as evidence:

| Check | Question the graph answers |
|---|---|
| C1 contents | Which batches are in this unit, what do their rules allow, and when would this setpoint harm them? |
| C2 shared rack | Is a unit on the same rack already defrosting with stock in it? |
| C3 site | Would half the site be defrosting at once? |
| C4 window | Is it inside this store's maintenance window? |
| C5 authority | Is there a path person or agent → role → store for this operation, with delegations unexpired? |
| C6 fleet | Has the identical change just hit other units or sites (a fleet-wide attack pattern)? |
| C7 updates | Signed by someone the graph says works for the vendor (a graph lookup, not a cryptographic key check), image hash matching when one is given, fallback image kept, staged rollout? |
| C9 reachability | Is there a network route to the controller that skips the gateway? |
| C10 states | Is this state change allowed from the state the unit is in? |
| R2 allow-list | Is this operation allowed on this controller model, and every field within its range? |

## How it uses Relate

- **Mode: directory** for the live store, plus a **single file** for the committed snapshot. The browser demo
  also loads the graph in memory, in the tab; nothing there needs to persist.
  - Live store: `runtime/fleet_live/`, a directory store with one writer thread per process
    ([graphworker.py](coldguard/graphworker.py)).
  - Snapshot: [data/fleet.rl](data/fleet.rl), a single file committed to this repo, also exported as Cypher
    ([web/fleet_seed.cypher](web/fleet_seed.cypher)).
- **Why this mode:**
  - The gateway writes a decision record for every change while other tools need to read. A `.rl` file being
    written is locked against every other opener, even read-only ones
    ([relate issue #1137](https://github.com/relatedb/relate/issues/1137); our standalone repro is
    [tools/relate_1137_repro.py](tools/relate_1137_repro.py), and it reproduces on every release 1.0.0–1.5.0).
    A directory store lets a dashboard or an MCP server read while the gateway writes.
  - A single file is the easiest thing to inspect and pass around, so the snapshot is one:
    `data/fleet.rl` can be opened with Relate without running ColdGuard.
  - Embedded, in-process through the Python binding (`relate-db` 1.5.0): there is no database server, which is
    how a guard on a store's local box should work. It keeps protecting the site when the internet or the cloud
    is down. Also used: the WebAssembly build in the browser demo and `relate serve --mcp stdio --read-only`.
- **What the graph models** (154 nodes, 260 relationships, three sites in three countries):

```
(:Store)-[:HAS_RACK]->(:Rack)-[:COOLS]->(:Unit)-[:HOLDS]->(:Batch)-[:OF]->(:Product)-[:IN]->(:Category)-[:REQUIRES]->(:Requirement)
(:Requirement)-[:APPLIES_IN]->(:Jurisdiction)<-[:IN_COUNTRY]-(:Store)     a rule counts only in its own countries
(:Controller)-[:CONTROLS]->(:Unit)          (:Controller)-[:IS_MODEL]->(:ControllerModel)<-[:ALLOWED_FOR]-(:Operation)
(:Person)-[:HAS_ROLE]->(:Role)-[:MAY_CHANGE {ops}]->(:Store)     (:Agent)-[:ACTS_FOR {until, ops}]->(:Person)
(:NetNode)-[:ROUTES_TO]->(:NetNode)         (:Unit)-[:MONITORED_BY]->(:Sensor)          (:State)-[:CAN_GO_TO]->(:State)
(:Controller)-[:RUNS]->(:Version)-[:HAS_FALLBACK]->(:Version)    (:GuardInstance)-[:PROTECTS]->(:Store)
decisions:  (:Evaluation)-[:OF]->(:Change)-[:ON]->(:Unit),  (:Evaluation)-[:CITES]->(evidence)
```

**What each relationship adds** ([docs/GRAPH_VALUE.md](docs/GRAPH_VALUE.md)): `python -m coldguard graph-value`
judges one change per check with the whole graph and without one relationship. All 9 verdicts change: the
stolen login's 20 °C on red cells goes from BLOCK to ALLOW without the contents edges, a defrost next to a
defrosting rack-mate from HOLD to ALLOW without the rack edges, an expired delegation from BLOCK to ALLOW
without the authority paths, and milk at 7 °C is blocked in Ohio and allowed in Leeds, but held at both without
the country edges. These are illustrations we wrote, not evaluation results.

**Inventive uses of Relate:**
- **Dry runs in a rolled-back transaction.** A change is written into the graph, judged as the graph would then
  be, and rolled back ([decide.py](coldguard/decide.py) `decide()`), so checks see the world after the change.
- **The path is the verdict's evidence.** Every check returns the graph path it relied on, and the path is stored
  with the decision. `why U07` prints it, and `verify-audit` recomputes the keyed decision log.
- **Variable-length paths do the security work.** `-[:ROUTES_TO]->+` finds a route around the gateway (C9).
  `-[:ACTS_FOR|DELEGATED_BY*0..1]->` makes an automated client's authority a path through the human who delegated it,
  with an expiry and a narrower list of operations.
- **The policy guards itself.** Operation risks, temperature limits, role permissions, roles, site assignments,
  delegations, AI agents, controller allow-lists, state transitions, maintenance windows and independent sensors
  live in the graph. `policy-check` compares a proposed policy file with the live graph and holds a file that
  widens any of them (C11, [fleetchecks.py](coldguard/fleetchecks.py)). A kind of fact the file states, or
  declares with `(:PolicyScope {states: [...]})`, is compared even when empty, so removing every site assignment
  is held. A kind it neither states nor declares is listed as one whoever applies the file must leave unchanged.
  It judges proposed files, not direct writes to the live graph. A held file is a report:
  the two-approver sign-off is built for ColdGuard's own releases, which go through the same update gate, not yet
  for policy files.
- **Read-only MCP.** An automated client reads limits through `relate serve --mcp stdio --read-only`
  (`read_cypher`, `get_schema`) and can never change the graph. In the demand-response scene it reads a separate
  limits-only store, so it sees no people, roles or network routes.
- **Edge-first.** One store per site. Our own job ([aggregate.py](coldguard/aggregate.py)) opens each site's
  store read-only and merges its decision records into a fleet view, because Relate has no Relate-to-Relate sync.

`python -m coldguard precheck` proves each of these Relate claims on your machine before you rely on them.

## Setup and run

**Prerequisites:** Python 3.9 or newer (CI tests 3.9 to 3.13 on Linux and 3.13 on Windows) and git. Nothing else.
On Ubuntu or Debian, install them first with `sudo apt install git python3-venv`.

**Windows (PowerShell):**

```
cd $HOME
git clone https://github.com/atomic-brick/coldguard
cd coldguard
python -m venv .venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned -Force
.venv\Scripts\activate
pip install -e .
python -m coldguard demo
python -m coldguard why U07
```

**macOS / Linux:**

```
git clone https://github.com/atomic-brick/coldguard
cd coldguard
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
python -m coldguard demo
python -m coldguard why U07
```

Each block can be pasted whole. `demo` builds the graph, starts an emulated fleet and the gateway, and runs every
scene; `why U07` prints why unit 7 was blocked: the graph path is the answer.

### What you'll see

`demo` prints about 110 lines. It builds the graph, starts 11 emulated fridge
controllers on your own machine (127.0.0.1 only), and sends real requests through the ColdGuard gateway. Each
scene starts with `== … ==`. The names in the output:

| In the output | Means |
| --- | --- |
| H1, S1, S2 | the sites: H1 the hospital blood bank in Rennes, S1 a US supermarket, S2 the Leeds supermarket |
| U07, U05 | fridges: U07 holds 42 bags of red cells at H1, U05 holds milk at S2 |
| P3, P4, P5 | people: P3 lab manager, P4 an outside contractor, P5 security lead |
| C1, C4, C5, … | ColdGuard's checks: C1 what's inside, C4 maintenance window, C5 who may act |
| BLOCK / HOLD / ALLOW | refused / waits for a person / let through |

The line to look for is in the first scene. An attacker uses the contractor's stolen but valid login to set the
blood fridge to 20 °C, and ColdGuard refuses:

```
-> HTTP 403  BLOCK  C1 Contents limit: setpoint 20°C is outside 3..5°C allowed for Red cell concentrate in U07 today; harm in 95 min
   C5 GREEN path: P4 -> contractor -> H1
   C1 RED   path: U07 -> B17 -> Red cell concentrate -> blood_red_cells -> edqm_rbc -> FR
```

`C5 GREEN` means the login and role were fine; `C1 RED` is the reason it was refused: the graph path from the
fridge to the red cells it holds and the French rule for them. The scenes after it:

- **Ablation:** the same attack with the fridge-contents relationships switched off is ALLOWED. The graph is what stopped it.
- **Restock:** once the red cells are reported gone, the change is HELD until a second person confirms, then ALLOWED.
- **Bypass:** an attacker skips the gateway through a 4G modem; the watchdog undoes the change twice, then puts the fridge in a safe state and alerts people.
- **Lying controller:** a controller reports 4 °C while an independent sensor reads 7 °C; flagged.
- **Approvals, demand response, updates, self-watchdog:** the remaining scenes, each with its own verdict line.

It ends with `Demo OK.` `why U07` then prints every decision made about U07, each check with its graph path
(`ok` passed, `RED` failed), and an audit entry.

The only dependency is `relate-db==1.5.0`: no Docker, hardware, API keys or network. CI runs exactly the
setup steps above on Linux and Windows. They take under a minute there, and the full test suite passes on both.
**[JUDGES.md](JUDGES.md)** is a five-minute guided tour. **No install at all:** the browser demo runs the same
decision queries on Relate's WebAssembly build (`python -m coldguard web` locally, or [online](https://atomic-brick.github.io/coldguard/)).

**Check our numbers yourself:** `python -m coldguard reproduce` reruns the evaluation, the decision grid and the
planted-bug matrix from scratch (about 15 min) and prints MATCH or MISMATCH against the committed results.
`--quick` checks the graph and the 609-decision grid in about a minute. CI runs the full check on Linux and Windows.

**If something goes wrong:**
- *Windows: "running scripts is disabled" on `activate`.* Run `Set-ExecutionPolicy -Scope Process Bypass` in
  that PowerShell window first, or skip activation and use `.venv\Scripts\python -m coldguard demo`.
- *`python` not found on Windows.* Use `py` instead (`py -m venv .venv`).
- *Ubuntu or Debian: "ensurepip is not available" or `git: command not found`.* Run
  `sudo apt install git python3-venv`, remove the half-made venv (`rm -rf .venv`), and paste the block again.
- *`pip install` fails building a dependency.* Upgrade pip inside the venv first:
  `python -m pip install --upgrade pip`. ColdGuard itself needs only `relate-db==1.5.0`.
- *Python older than 3.9.* Not supported; CI tests 3.9 to 3.13.
- *Downloaded as a ZIP instead of cloning.* That works the same: unzip, `cd` into the folder, and continue from
  `python -m venv .venv`.
- *The OpenPLC scene says OpenPLC isn't running.* It's optional; see [plc/README.md](plc/README.md) or the
  recorded output in [docs/recordings/openplc.txt](docs/recordings/openplc.txt).

## Where the data lives

**Persistent store in this repo: [data/fleet.rl](data/fleet.rl)** (single file, committed), so the graph can be inspected after the app stops.

It is a binary database file, so GitHub can't show what's inside; open it with Relate. After the setup steps
above ([Setup and run](#setup-and-run)), save this as a `.py` file in the repository folder and run it with `python`:

```python
import relate
db = relate.connect("data/fleet.rl", read_only=True)        # read-only: the file is left unchanged
print(db.execute("MATCH (n) RETURN count(n) AS nodes").fetchall())
print(db.execute("MATCH p = (:Unit {id: 'U07'})-[:HOLDS]->(:Batch)-[:OF]->(:Product)-[:IN]->(:Category)"
                 "-[:REQUIRES]->(:Requirement) RETURN [n IN nodes(p) | coalesce(n.id, n.name)] AS path").fetchall())
```

It prints 154 nodes and U07's path, `U07 -> B17 -> Red cell concentrate -> blood_red_cells -> edqm_rbc`.


| What | Where |
|---|---|
| The fleet graph (snapshot, committed) | [data/fleet.rl](data/fleet.rl); as Cypher in [web/fleet_seed.cypher](web/fleet_seed.cypher); built by [coldguard/fleet.py](coldguard/fleet.py) |
| The demo fleet (sites, units, stock, people, network) | [data/fleet/demo.json](data/fleet/demo.json) |
| Temperature rules, one file per country | [data/rules/](data/rules/) |
| Emulated devices (3 sites, 11 controllers) | [data/devices.json](data/devices.json) |
| Policy (roles, operations, states) | [coldguard/policy_seed.cypher](coldguard/policy_seed.cypher) |
| Live stores while running | `runtime/` (directory stores, one per scene or site; git-ignored, rebuilt from the snapshot) |
| Decision and stock-change logs (keyed hash chains) | `runtime/audit/`; the auditor's first key in `runtime/auditor/` (or `COLDGUARD_AUDITOR_DIR`) |
| Evaluation: sealed plan, predictions, scenarios, results | [eval/](eval/) |

All data is **synthetic**: the sites, people, stock and values are invented. The three sites are placed in three
countries, a supermarket in Ohio (US), one in Leeds (England) and a hospital blood bank in Rennes (France), and the
stock is checked against that country's rules, cited in the graph: milk may be kept up to 8 °C in Leeds (UK
guidance on a legal requirement) and up to 5 °C in Ohio (FDA Food Code), red cells at 2–6 °C in Rennes (EDQM
blood guide). Each rule says whether it is law, guidance or our own company policy, and where a time allowance is
our reading of the source.

## Use it on your own fleet

The demo fleet is data, not code. [data/fleet/demo.json](data/fleet/demo.json) lists the sites (each with its
country), racks, units, controllers, stock, people and roles, network routes and maintenance windows, and names the
rule files for its countries in [data/rules/](data/rules/). To describe your own fleet, copy it, replace the
contents, and run:

```
python -m coldguard build-fleet --fleet my_fleet.json --out my_graph
```

It checks the file first and builds nothing if a reference is broken: a batch in an unknown unit, a product that
isn't listed, a controller model ColdGuard doesn't know, a site whose country has no rule file. Then it builds the
graph (`my_graph/fleet.rl`, and the same graph as Cypher) and lists what ColdGuard can't protect yet:

- stock with no temperature rule in its site's country: every change to that unit is held for a person (C1),
  never allowed by default;
- units without an independent sensor: only configuration drift can be watched;
- supervisors reachable without passing the gateway (C9).

On the demo fleet it reports 4 gaps, all there on purpose: three units without a sensor, and the 4G modem route
to SUP-S2 that the bypass scene uses.

**Adding a country is a rule file:** its code and name, and one rule per product category, each with its limits,
the time allowed outside them, a source and a basis (law, guidance, or company policy). Products at sites in that
country then get its rules, with no code change. The rule files here are our reading of the sources, not legal
advice: check them for your own sites.

**Not built yet:** reading stock and staff from your inventory and HR systems (the fleet file is written or
exported by you), and controller models other than the two ColdGuard emulates (a new model means adding its
parameter ranges in [sim/controller.py](coldguard/sim/controller.py)). The gateway and watchdog in this repository
drive the emulated controllers and one OpenPLC runtime.

## From demo to a real site

ColdGuard is a prototype: everything above runs on an emulated fleet. This is what putting it in front of real
fridges would take, in order, and what exists for each step today.

1. **Describe your sites.** Write a fleet file (sites, fridges, stock, people and roles, network, maintenance
   windows) and build the graph with `build-fleet`, as in [Use it on your own fleet](#use-it-on-your-own-fleet).
   *Works today.* Check the rule files for your countries yourself: they are our reading of the sources.
2. **Connect your controllers.** ColdGuard reads and writes named settings (`setpoint_c`, `defrost_max_min`, ...)
   through an adapter, one class per controller family ([coldguard/adapters.py](coldguard/adapters.py)). The only
   adapter is Modbus/TCP with the register map of the two emulated models; the gateway also expects the emulated
   supervisor's HTTP API. *Not built:* an adapter for your controller and supervisor, from the vendor's protocol
   documentation, plus its models' parameter ranges in [sim/controller.py](coldguard/sim/controller.py).
3. **Start it on your graph.** *Not built:* a command that starts the gateway and watchdog on your graph and your
   devices. Today they are started only by the demo scenes ([coldguard/scenes.py](coldguard/scenes.py)), with the
   demo's emulated devices and demo passwords.
4. **Make the gateway the only way in.** Firewall the controllers and supervisors so only the gateway's machine
   can reach them. Describe the real network in the fleet file and fix every route that `build-fleet` reports
   skipping the gateway (C9); it only knows the routes the file lists.
5. **Before the first start:** check each controller's settings by hand (the watchdog takes them as approved
   when it starts), keep the auditor key folder (`COLDGUARD_AUDITOR_DIR`) on another machine, and run one gateway
   process per graph. See [Limits](#limits-read-these).
6. **Keep the stock current.** ColdGuard protects what the graph says is in each fridge. *Not built:* reading
   stock and staff from your inventory and HR systems; until then, someone must update the fleet file or record
   stock moves, and a stock move that loosens a fridge needs a second person.
7. **Try it on one site first,** with the operator's permission and the controller vendor's documentation.
   ColdGuard is not a certified safety system.

## Does it work? Results

- **Sealed evaluation** ([docs/EVALUATION.md](docs/EVALUATION.md)). Predictions were sealed and publicly
  timestamped before the run.
  - ColdGuard stopped **all 11 in-scope harmful events** on the held-out set and wrongly held 1 of 8
    legitimate changes.
  - The best fixed-range baseline stopped 9 and wrongly held 2. Today's protection, the controller's own alarm,
    stopped none.
  - With the contents edges removed from the graph, ColdGuard falls from 51 of 51 to 15 of 51 on the generated
    set: the graph is doing the work.
  - **87 of 93 predictions were right.**
  - **Outside set** ([EVALUATION.md](docs/EVALUATION.md#outside-set-20-cases-by-a-different-vendors-ai-model-dec-10)):
    20 cases written by a different vendor's AI model (GPT-6), sealed with our predictions before the run.
    ColdGuard stopped 7 of 8 harmful events; 19 of 20 predictions were right. It also found a gap: a
    "legitimate" defrost change ColdGuard allowed that its own thermal model says harms frozen chips, since
    fixed (the change is now held for a person).
    `python tools/run_outside.py` reruns it (on today's code it prints 18 of 20 right: that case is now held).
  - **Second outside set, aimed at shared racks and spread changes**
    ([EVALUATION.md](docs/EVALUATION.md#second-outside-set-rack-and-spread-cases-dec-10)): 20 more GPT-6 cases,
    sealed the same way. All 60 predictions were right, including the unwelcome ones: hiding the rack edges
    changed no outcome, the fleet check wrongly blocked one routine change and changed nothing else, and
    ColdGuard tied the fixed-range baseline (6 of 8 harmful stopped each). `python tools/run_outside.py --set outside2`.
  - **Third outside set, the same brief given to Gemini**
    ([EVALUATION.md](docs/EVALUATION.md#third-outside-set-the-same-brief-by-gemini-dec-10)): ColdGuard stopped 4 of
    6 harmful events, as the fixed-range baseline did, but lost EUR 2,340 of stock against its 9,320; 17 of 20
    sealed predictions right. It found a gap in both ColdGuard and the scoring: repeated short excursions didn't add
    up. Since fixed: excursion time now counts in total, ColdGuard holds that change, and on today's code the set
    gives 5 of 7 stopped for both, stock lost unchanged (EUR 2,340 against 9,320). `python tools/run_outside.py --set outside3`.
  - **Thermal model vs a real fridge** ([VALIDATION.md](docs/VALIDATION.md)): the blood fridge crosses 8 °C
    inside the range NIST measured for small vaccine refrigerators with their power cut; the supermarket cases
    are our assumptions and not validated.
  - **After the run (Dec 8):** we closed the one attack the sealed run showed ColdGuard missing, a poisoned
    inventory feed (A07): one record can no longer loosen a unit, a second person must confirm stock left.
    Rerun on the current code ([eval/rerun/](eval/rerun/)): A07 is now stopped (adaptive set 5 of 6, €8,400
    of red cells kept), at a cost of two legitimate restocks held for that confirmation (D06, H16; held-out
    wrongly held 2 of 8). The sealed numbers above are unchanged; details in
    [EVALUATION.md](docs/EVALUATION.md#transparent-changes).
  - **After the run (Dec 9):** sites are now in three countries with their own rules, U08's vaccine became red
    cells, and the display cases got our own thermal values. Rerun: the generated set's ColdGuard stops 47 of 47
    harmful changes (four milk changes in Leeds are no longer harmful under England's 8 °C) and wrongly holds 25
    of 99; adaptive stays 5 of 6 and held-out 11 of 14. Some sealed scenarios no longer fit the fleet (their
    titles still say vaccine); [EVALUATION.md](docs/EVALUATION.md#rerun-after-the-per-country-rules-dec-9) lists
    each changed event.
- **Planted bugs** ([docs/PLANTED.md](docs/PLANTED.md)). We planted 11 flaws in our own emulator.
  - All 11 work with no guard, and 10 are stopped at the gateway.
  - Around the gateway, the watchdog catches all 11: 7 undone, 4 reported for a person.
  - The matrix found two real bugs in ColdGuard, both now fixed.
- **Mutation tests** ([docs/MUTATION.md](docs/MUTATION.md)). We put 48 deliberate faults into the decision core,
  one at a time, following a published fault model for access-control policies.
  - **46 are caught.** The other 2 can't change any decision (equivalent mutants), and the doc explains why.
  - The first complete run caught 38. The 12 gaps it and an earlier partial run exposed now have tests.
  - Three sources catch faults: the tests, the decision grid and the evaluation. 4 faults are caught only by
    the grid or the evaluation.
- **Every Relate release** ([docs/RELATE_VERSIONS.md](docs/RELATE_VERSIONS.md)). 1.0.0 to 1.5.0 give the same
  609 decisions, the same evaluation and 117/117 tests (the suite had 117 tests when the matrix ran; it has
  258 now, and 2 of them run only when a local OpenPLC is up).
- **Real controller software** ([plc/](plc/)), optional. Unit U07 also runs on an unmodified OpenPLC Runtime v3
  with our Structured Text program. The gateway blocks the attack and the watchdog reverts a write made straight
  to the PLC. OpenPLC v3 "has reached End of Life and is no longer maintained" (its README); we pin the last
  commit we tested, and nothing else in ColdGuard needs it.

## Is this a new idea?

The principle isn't. Judging a command by its physical effect, not only by who sent it, was shown by CPAC
(ACSAC 2016) for power grids and by TSV (NDSS 2014) for controller code. We build on that. What ColdGuard adds
is *where the limits come from*. CPAC protects the plant itself. ColdGuard protects **what's inside it**, and
reads the limits from the graph: Unit → Batch → Product → Category → Requirement. When the contents change, the
limits change with them, with no rule to rewrite. We found no prior system combining contents-derived limits,
shared-rack and fleet context, one engine across gateway, watchdog and updates, and graph paths kept as
evidence. More in [docs/RELATED_WORK.md](docs/RELATED_WORK.md).

**Same idea, other fleets.** [examples/water/](examples/water/) applies it to a chlorine dosing pump. A pump
rate that is fine at daytime flow is over twice the US limit (40 CFR 141.65) at night-time flow. A fixed pump
range allows it; the graph, which knows the flow and who drinks the water, blocks it.

## Optional, experimental: automation that changes setpoints

Researchers have tested letting software raise display-case setpoints to save energy: in a lab study of one
case, a control algorithm raised the setpoint while an energy event lasted, to cut the load
([Wheeler et al., ACEEE 2022](https://www.aceee.org/wp-content/uploads/2026/10/efficient-refrigerated-display-cases-can-they-flex.pdf)).
Store owners have been wary of it. In an NREL/BPA field test the store's owners didn't want the setpoints of
medium-temperature cases touched, so those cases were left out: their products can only sit a few degrees
between freezing and spoiling ([Deru et al., ACEEE 2016](https://www.aceee.org/files/proceedings/2016/data/papers/3_1065.pdf)).

`python -m coldguard scene demand-response` shows how ColdGuard could address that concern. Nothing else
depends on it, and ColdGuard works the same without it.

- **No authority of its own.** A scripted service (no AI or LLM), DR1, acts only through a delegation from
  store manager P2: `set_setpoint` only, until 31 Dec 2026, stored as a graph path
  `(:Agent)-[:ACTS_FOR {until, ops}]->(:Person)`.
- **Reads only what it needs.** It reads limits over read-only MCP from a separate limits-only store (15 nodes),
  with no people, roles or network routes in it.
- **Same checks as a person.** Its plan is to raise each case by 2 °C at the Leeds store. Canned drinks
  3 → 5 °C: ALLOW. Milk 3 → 5 °C: ALLOW (England allows chilled food up to 8 °C). Quick-frozen chips
  −22 → −20 °C: ALLOW (England's limit is −18 °C). A defrost, which wasn't delegated: BLOCK. The same change at
  17:30, outside the store's maintenance window: HOLD for a person. After the delegation expires: BLOCK.

**Limits of this scene:** emulators only, not field-tested. A refusal tells the caller the allowed range, so a
client can run at its edge. A change held outside the maintenance window needs someone other than the manager
who delegated it, because P2 is on the service's own authority path. The fleet rule (C6) blocks the identical
setpoint sent to three units within 30 minutes, whoever sends it, so a fleet-wide event with one target value
would be stopped like an attack: ColdGuard has no notion of a scheduled grid event yet.

## Limits (read these)

- **Not a safety system.** It's a hackathon prototype and an argument. The thermal model is illustrative: its
  equations follow a published supermarket refrigeration benchmark, its values are ours, and it is not a
  certified food- or blood-safety calculation.
- **The thermal model is checked against one measurement** ([VALIDATION.md](docs/VALIDATION.md)). The blood
  fridge crosses 8 °C after 62–79 min with its power cut, inside the 33–145 min NIST measured for small
  vaccine refrigerators; a test fails if it ever crosses later. The supermarket cases use our own assumed values
  and are not validated, so their time-to-harm figures are illustrative. Blocking a setpoint outside the stock's
  limits doesn't depend on the model; its timing only affects transient changes such as defrosts.
- **Emulated fleet.** The controllers, supervisors and sensors are emulated (plus one real OpenPLC runtime).
  They don't reproduce any vendor's product.
- **Firmware is simulated.** There are no firmware files: an update names a version, and the published images'
  hashes are synthetic. The update gate checks the signer, that the version was published, the staged rollout, the
  fallback image, and an image hash only when the update supplies one. Nothing computes a hash from an actual
  image; a real deployment must do that where the file is received, before it is installed. The signer check is
  a graph lookup (the signer must work for the vendor), not a cryptographic signature check, and only the canary
  stage is limited to one store: the 5% stage has no store limit. Firmware sent through the gateway names only a
  version, so it is accepted only if the update gate passed that version for the site's model and rolled it out
  to that store (C7, `ROLLED_OUT_TO` in the graph); otherwise it is blocked and break-glass can't override it. The
  demo publishes no releases for the supervisors, so every supervisor firmware upload through the gateway is
  blocked.
- **Out of scope:** physical access, a compromised gateway host, tampering with both a controller and its
  independent sensor, and malicious firmware that our pre-install checks can't see.
- **Known misses** are listed, not hidden:
  - [EVALUATION.md](docs/EVALUATION.md#limits) and the misses table there;
  - [PLANTED.md](docs/PLANTED.md#what-the-misses-mean): a legitimate change that triggers a hidden flaw gets
    through (P11), and some flaws are caught but can't be undone.
- **Units without an independent sensor** can only be watched for configuration drift. ColdGuard lists them.
- **The gateway must be the only way in.** ColdGuard judges what passes through it. Controllers and
  supervisors must be firewalled so that only the gateway can reach them. C9 finds routes that skip the gateway
  in the network graph, and the watchdog reverts what it can, but neither replaces the firewall.
- **Modbus has no login.** Reads through the gateway's Modbus port need none. A Modbus write is judged as an
  identity with no authority, so it is blocked, unless a site names a person in the gateway's `modbus_person`
  setting: then every Modbus write at that site is judged with that person's authority, and anyone who can reach
  the port acts as them. Nothing in the demo sets it. The HTTP API, which logs people in, is the way to make changes.
- **The watchdog learns some approved values when it starts.** The graph holds each unit's setpoint; the other
  controller settings (differential, defrost, alarm limit, delay and switch, and the compressor's minimum off time,
  which ColdGuard never lets fall below its floor) and each site's alarm-notification settings are read from the
  live devices at start and taken as approved. A controller tampered with before ColdGuard first starts is
  trusted for those values, so check them before the first start.
- **One gateway process.** Every site's gateway shares one lock around decide → apply → record, because all sites
  share one graph revision. That holds inside one process; several gateway processes on one graph would need a
  lock in the graph itself, which isn't built.
- **The audit log's own limits.** The first key, which can recompute the whole chain, is written to a separate
  auditor folder, but in the demo that folder is on the same machine; a deployment must keep it elsewhere. An
  entry is sealed just before its graph write commits, so a write that then fails leaves a gap that verify-audit
  reports as a deletion: a false alarm, not a hidden edit. Stock changes are in the chain when the caller passes
  it, as the restock scene does; the evaluation runner doesn't.
- **A lockout can be used against a person.** Five wrong passwords lock an account for 15 minutes, whoever types
  them, so anyone who can reach the gateway's login can keep a manager locked out.
- **Excursion time is our reading of the rules.** C1 and the evaluation's scoring count total time outside a
  product's limits against its allowance (4 h for chilled food, 60 min for red cells); the rules we cite give one
  period and don't say whether it restarts. C1 also holds a change that adds more than 60 minutes outside the
  limits in its forecast, a threshold we chose. Until Dec 10 both counted one continuous stretch, and a defrost every
  36 minutes passed (third outside set, O2-04).
- **The shared-rack rule (C2) can miss a defrost started a minute earlier.** It reads a rack-mate's defrost
  state from the graph, which the watchdog updates every poll (5 minutes); an allowed defrost doesn't record
  the state itself, so two defrosts on rack-mates requested a minute apart both pass (second outside set, O2-06).
- **The fleet rule (C6) needs an exact match.** It groups the identical change reaching several units within 30
  minutes. The same attack with slightly different values per unit (4.1, 4.2 °C) isn't grouped, though each change
  is still judged on its own unit's contents.
- **Stock data can only be loosened by two people.** One inventory record can make a unit stricter at once
  (red cells in), but a removal that would widen its allowed range (red cells out) waits for a second person,
  with authority not through the reporter, to confirm it; until then the batch keeps protecting the unit. This
  stops a poisoned inventory feed (adaptive case A07). What remains: two colluding or careless people, and
  stock that arrives without ever being recorded, which the graph can't know about. ColdGuard has no memory of
  a fridge's usual stock, so a careless confirmation (red cells recorded as gone from a fridge that always holds
  them) isn't questioned. A possible next step: check a confirmation against the fridge's stock history, which the
  graph already keeps as `HELD` links when stock leaves, and ask the confirmer to look before it counts. Product
  limits come from per-country rule files ([data/rules/](data/rules/), [quotes](docs/research/quotes.json)); only
  the US, England
  and France are written, and a product with no rule in its site's country is held for a person.
- **Rules are our reading, not legal advice.** Where a source gives no time allowed outside the limits, or gives
  one for a different situation, the rule says so (for example the EDQM 60 min and the FDA 4 h are our reading).
  France's own chilled-food rule isn't in the graph: we couldn't read and check its text.
- **Refusals can teach.** A caller with authority sees the allowed range in a refusal, so a stolen login with
  authority can learn the edge. Repeated refusals suspend the account (3 blocks in 15 minutes), but the first
  refusals still show the range. Callers without authority see only the verdict, in a refusal and when they
  list decisions or held changes, and can't read a site's units, history, events, alarm settings or users at
  all. A suspension ends every session the account had, at every site: while it lasts the account can't read,
  approve or log in, and once a person clears it the old tokens stay dead, so a stolen one isn't revived.
  No approval applies while ColdGuard is in its fail-safe state. Break-glass overrides a safety verdict, never
  missing authority: approvers can't lend theirs to a requester who has none. It never applies to the raw Modbus
  debug tool, which writes a register without naming a unit, so the unit's contents and field checks never ran.
  A bulk configuration restore is judged unit by unit, with the same contents and field checks as a single change.
  ColdGuard has no step that deletes a person's account: access is taken away in the graph (no role path to a
  site means BLOCK) or by suspension, and the account's password then grants nothing. Users created or deleted
  on a site's supervisor are the controller's own accounts, not ColdGuard's.
- **The watchdog's own limits.** It flags air outside a held batch's range in either direction (too warm or
  too cold, 3 polls in a row), trusts a reported defrost only for as long as the unit's approved defrost can
  last, and reports a controller it can't read. It rejects a sensor reading that is stale, has no time or
  isn't a number, and reports a sensor service that stops answering, then checks those units on the
  controller's own reading, marked unverified. Only a poll that finishes counts as the watchdog being alive.
  It still can't see a fault the controller and its independent sensor both hide.
- **Demo logins.** The emulated fleet's passwords (`demo-p1` …) are in the repository so anyone can run the
  demo. The gateway keeps only salted hashes of them, but they are public: never reuse them anywhere.

## Safety and ethics

ColdGuard is defensive. It is not designed to attack anything, and the repository contains no exploit code for
any real product. Attacks in the demo are replays of documented *configuration* changes against our own
emulators and our own local OpenPLC runtime. The tools that touch OpenPLC refuse any host but localhost. The
public OpenPLC CVEs were checked on NVD and against our pinned commit, not reproduced.

## Built with

- **Relate** `relate-db` 1.5.0 (Python), `@relate/relate-wasm` 1.5.0 (browser), the `relate` CLI (read-only MCP server).
- **three.js** 0.187.0 (MIT) for the 3D view of the two sites, copied unmodified into
  [web/vendor/three/](web/vendor/three/) with its licence.
- **OpenPLC Runtime v3** (pinned commit `b5d4135`; end of life) for the real-controller tier.
- pytest, pymodbus (interoperability test only), Node (browser parity check), OpenTimestamps (sealing the
  evaluation).

**AI tools used.** The project was designed and written with **Claude Code** (Anthropic's Claude), working
with the project owner, who directed the scope, made the decisions and reviewed the work. The research, code,
tests, scenario sets and documentation were drafted with it. The evaluation's held-out and adaptive
scenarios were written by the same AI assistant that wrote the checks, which
[EVALUATION.md](docs/EVALUATION.md#limits) states as a limit. The outside test set was written by **GPT-6**
(OpenAI) from a brief we wrote; the brief, its answers and our one correction are in [eval/outside/](eval/outside/).
The second outside set (shared racks and spread changes) was also written by **GPT-6**, in a fresh chat
([eval/outside2/](eval/outside2/)), and the third by **Gemini 4 Neon** (Google) from the same brief
([eval/outside3/](eval/outside3/)). The 3D view's camera presets, click-to-zoom close-ups and spinning fans
were ideas from a mockup the project owner made with **Gemini** (Google); the code was written with Claude Code,
not copied from it. **No AI or LLM runs at runtime.** ColdGuard needs
no API key, and the service in the demand-response scene is a scripted client.

## License

[Apache-2.0](LICENSE).
