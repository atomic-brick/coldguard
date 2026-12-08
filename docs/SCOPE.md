# ColdGuard — Final Scope

> **Safety shouldn't depend on what you can afford to replace.**
> *Authority isn't enough. The fridge's contents decide.*
>
> (Tagline only. The principle is prior art: CPAC, ACSAC 2016; TSV, NDSS 2014. The README claims only the
> combination; see §0.)

**Mission:** businesses run old refrigeration controllers because replacing infrastructure across hundreds
of sites costs more than they can spend at once. They shouldn't be punished for that. ColdGuard is a
*compensating control*: it protects equipment you can't replace yet, so you can upgrade on your own
schedule instead of under attack. (Frame it as freedom from forced replacement, never "freedom to never
update".)

Use it in: README line 1 · Devpost "Inspiration" · the video's first 10 seconds and last line.

A guardrail for legacy cold-chain refrigeration. ColdGuard sits in front of controllers the owner
can't replace. It checks every change against what the change endangers, with Relate graph paths
as proof, whoever sends the change and however it arrives.

Target: Relate by Neo4j Hackathon. The deadline is **Fri Dec 11, 6:00 PM PST = Sat Dec 12, 7:30 AM IST**.
We aim to submit on the evening of Dec 11 IST.

---

## 0. Research findings (Dec 5) — these override anything below

Full survey with all sources: `reports/ColdGuard literature survey.md` (38 corrections, 30 design changes,
priority P0/P1/P2). The ones that change the build:

**Novelty — claim the combination, not the principle.** Judging a command by its physical effect is prior
art (CPAC, ACSAC 2016; TSV, NDSS 2014; EPPIPS 2023). Authority graphs (Zanzibar) and impact graphs
(MulVAL, CyGraph on Neo4j) exist. What we found no precedent for: limits derived from each unit's current
contents + shared-rack and fleet context, one engine across gateway, watchdog and vendor updates, and graph
paths stored as evidence. Phrase as "we found no prior system that…", never "first".

**Relate architecture (P0).**
- A `.rl` file being written can't be opened by anyone else (issue #1137), and `--read-only=live` works only
  on directory stores. → Runtime uses a **directory store** with **one writer process**; MCP/CLI/dashboard
  read it via `--read-only=live`; the committed `data/fleet.rl` is built directly from the fleet definition
  by `python -m coldguard build-fleet` (`store.build`).
- No Relate-to-Relate sync (`pull`/`push` talk to Neo4j/Aura only). → Edge-to-fleet sync is a **Python
  merge job** (read each store read-only, `MERGE` on stable keys).
- The browser (WASM) build can't open `.rl` files and has no transactions. → Commit a **Cypher seed script**
  generated from `fleet.rl`; the page loads it into an in-memory DB and rebuilds it per replay.
- Pin `relate-db==1.5.0`; open committed stores read-only (a newer writable open migrates them).
- Dry runs use `conn.autocommit = False` + `conn.rollback()` (Python only). Use spawn, not fork.

**Gateway and checks (P0).**
- Widen the allow-list from ~6 commands to **≥10 operation classes**: setpoints, defrost start, defrost
  termination temp / max defrost time, defrost schedule, alarm limits and delays, alarm notification
  settings, user/profile management, config import/restore, firmware/OS upload and rollback, history-log
  clearing, the XWEB debug/Modbus tool.
- **New check: alarm integrity** — any change that weakens or disables alarms is RED.
- 50°C needs heaters, so changes to defrost termination and max defrost time are guarded like setpoints.
- Return the allowed range and a counterexample path with every HOLD/BLOCK (CPAC, TSV).
- Separate bounds per operating state: cooling, defrost, drip.
- Gateway must be the **only** network path, including third-party remote-monitoring links (the EFS route).

**Watchdog (P0).** Never trust controller-reported temperatures (alarms were silenced); use the independent
sensor. Add a fourth outcome, **ESCALATE**, for when REVERT fails (lockout). Add cumulative slow-drift
detection (Urbina 2016). Treat time-to-harm as a recovery margin: HOLD only if margin > human review time.

**Physics (P0).** The Larsen benchmark (parameters via the mintOC wiki and IFAC 2008 reprints) has no ambient
term. Add an ambient-coupled load (~140–182 W/K) and a defrost-heater term (~3.5 kW at 25°C ambient to
reach 50°C). Model goods respond faster than real product cores, so time-to-harm is conservative; say so.
The compressor restart delay is our own engineering choice (Danfoss defaults to none); label it.

**Limits table (P0).** Frozen −18°C (89/108/EEC Art. 1(2), tolerance Art. 5); FDA Food Code 5°C (§3-501.16),
4 h / 6 h TPHC (§3-501.19); UK 8°C legal; WHO vaccines 2–8°C; EDQM red cells 2–6°C (§4.2.3), platelets
20–24°C (§4.2.4), plasma ≤ −25°C (§4.2.5); insulin 2–8°C. Reg. 853/2004 point numbers and Reg. 37/2005
still unverified.

**Evaluation (P0–P1).**
- Ground truth = thermal simulation with **no guard**, not the Python oracle (that's only a differential test).
- Three scenario sets reported separately: dev, **held-out** (written blind to the checks), generated.
- Benign soak of simulated store-weeks → **false holds per store per month**.
- Adaptive attacks aimed at ColdGuard (slow drift, inside approved windows, replayed approvals, sensor spoofing).
- Add a "no guard" baseline; tune B2 equally; score per attack event, not per sample.
- Seal predictions and the analysis plan, and **anchor the hash publicly** (git dates are author-set).
- Audit log: forward-evolving HMAC, signed checkpoints anchored outside the repo, clean-close marker.
  Replay proves reproducibility, not authenticity — say so.
- Mutation tests from the XACML fault model; planted bugs reported as a containment matrix.

**OpenPLC.** v3 is archived / end of life — fits the "legacy" story. Pin a commit; avoid `--privileged`.
Default login confirmed Day 1; all five CVE IDs confirmed on NVD Dec 6 ([PLANTED.md](PLANTED.md)).

**Devpost overview verified Dec 5** (built-in browser; only the fetch tool got 403): judges, criteria and
submission checklist, now in §10 and §18. **Still unverified:** the full rules page (user reads it), Reg. 853/2004 points,
Reg. 37/2005, and the "50°C after six hours" timescale. (The `openplc/openplc` login was confirmed Day 1.)

---

## 1. Problem (real, sourced)

- **Oct 11–12, 2026:** attackers used controllers' web interfaces to start "abnormal, indefinite defrost
  cycles" with temperature alert sensors "simultaneously disabled" (Paris prosecutor, via France 24). France
  says up to 700 sites were *targeted* (Foreign Minister Barrot); press counted 250–350 affected stores, and
  Intermarché alone reported 150. Temperatures reportedly reached 50°C (the "after six hours" timing is
  Wikipedia-only; don't quote it). Food worth "millions of dollars" was lost (Cybersecurity Dive); Midnight
  Blue says "tens of millions of euros".
- **Nov 2, 2026:** a second wave hit at least 115 supermarkets, including in Belgium, Sweden, Estonia,
  Ireland, the Netherlands, Finland, Luxembourg, Portugal and Italy (sources differ on the exact list).
  Some setpoints were raised straight to 50°C (ICA Sjöbo, Selver Estonia); a UK butcher's fridges were set
  to 18°C. The one measured contrast: a 50°C setpoint caught within ~10 minutes in Estonia gave only a
  2–3°C rise.
- **Blood banks (early Nov):** three French Blood Establishment (EFS) sites: thresholds raised to
  "extremely high levels" (EFS; reportedly 110°C). Entry was via a third-party component in supplier
  Coolworld Rentals' remote-monitoring software, not necessarily a Danfoss/XWEB interface. Plasma is stored
  frozen (≤ −25°C), so these were **plasma freezers**. EFS's "monitoring and alarm systems quickly detected
  the change"; no blood products were lost.
- **Where alarms lived inside the compromised controller, they were silenced** (France, Slovenia, Israel).
  That is the case for ring 3. No source says EFS's monitoring was independent of the compromised system,
  so it is not proof that ring 3 works.
- **Nov 26, 2026, Tolmin, Slovenia (Salamerija Alpija):** freezer chambers set to 100°C, the technician
  locked out, **no alarm fired**; an employee caught it on a routine check; ~€250k of stock at risk, none
  lost. **Israel (May 2026, per Profero via NPR):** safety limits changed, credentials changed, alerts
  disabled, forensic evidence destroyed; plant down over a week.
- **Denial-of-view:** Team82 showed a controller displaying the correct temperature while its fans were
  off; CISA calls this "denial-of-view". The watchdog must never trust controller-reported temperatures.
- **Attack vector: officially unconfirmed.** Documented weaknesses: a date-derived "code-of-the-day" login on
  AK-SM 800A before R4.2 (CVE-2025-41450: empty username, five-digit code, full Supervisor rights); XWEB
  factory account Admin/Admin with a date+MAC support password; default passwords confirmed by Danfoss in
  Dutch cases. Danfoss says most affected units were legacy or outdated (AK-SM800, end of life 2021;
  AK-SC355, phased out 2016). No official source says which flaw the attackers used.
- **CERT-FR alert CERTFR-2026-ALE-012** (cert.cyber.gouv.fr) ran Oct 12 – Dec 1, 2026 and is closed; CERT-FR
  says closure does not mean the threat has ended. It names Danfoss AK-SM / AK-SC and Copeland / Dixell
  XWEB, gives no CVEs, and says to "review full config, especially defrost schedules".
- **Still exposed:** counts differ by scan and date: ~350 AK-SM 800A, down from >550 earlier that week
  (Shadowserver, ~Oct 14); 2,765 (Censys, per Claroty); 3,726 (Shodan, Aug 19, per Zscaler); 4,980 hosts
  referencing Danfoss (Shodan via International Cyber Digest, Oct 13). Bitsight says raw counts are inflated
  by honeypots; credible observations fell from 1,427 to 975 by Nov 3. Say "hundreds to thousands, depending
  on the scan" and cite the scan.
- **Patching isn't available.** Midnight Blue's six AK-SM800A pre-auth stack overflows are tracked as
  **CVE-2026-129713** (CISA ICSA-26-328-03, Nov 24; CVSS 9.8; affects ≤ 5.4.0; no fix until 5.5.x). One is
  reached via the User-Agent header, so Strict mode doesn't close it; code runs as root with no secure boot,
  so persistence can survive a factory reset. Earlier flaws: CVE-2025-41450 fixed in R4.2; CVE-2025-41451
  and -41452 in R4.3.1. AK-SM800, AK-SC355 and XWEB EVO are end of life and will never be patched. Ireland's
  NCSC: "updating firmware, changing default passwords, and enabling strict session control are
  insufficient on their own"; end-of-life gear needs replacement or "additional protective controls". CISA
  asks operators to "define reasonable setpoint limits … and alert on deviations" (that is C1).
- **US:** at least six military commissaries had freezers warm and spoil food (Fort Huachuca's went into
  defrost mode). No cyberattack is confirmed; DCIS, Army CID and Cyber Command are investigating. Say
  "investigated as possible", never "hacked".
- **Why the obvious fixes fail:** attackers used legitimate configuration functions, logging in with
  default or bypassable credentials. A signed vendor update can be malicious (SolarWinds, 2020: "a SolarWinds
  digitally-signed component") or simply wrong (CrowdStrike, 2024: Microsoft estimated 8.5 million Windows
  devices affected, < 1% of all). Authority checks alone don't protect stock.
- **Every authority's first fix is taking controllers off the internet.** ColdGuard adds to that; it
  doesn't replace it.

Sources (cite in the README; all opened during the Dec 3–5 survey; full list in
`docs/research/ColdGuard literature survey.md`):
- Official: CERT-FR https://cert.cyber.gouv.fr/alerte/CERTFR-2026-ALE-012/ ·
  CISA fact sheet https://www.cisa.gov/resources-tools/resources/us-government-partners-urge-hardening-industrial-refrigeration-and-cold-chain-monitoring-systems ·
  CISA ICSA-25-140-03, ICSA-26-057-10, ICSA-26-328-03 · NCSC-IE https://www.ncsc.gov.ie/pdfs/2611130306_New_Vulnerabilities_in_Refrigeration_Controllers.pdf ·
  Danfoss update guide https://assets.danfoss.com/documents/latest/615405/BC576633631268en-000105.pdf ·
  Dixell/Copeland bulletin https://dixell.fr/wp-content/uploads/2026/10/Recommandations-pour-une-utilisation-securisee-des-superviseurs-XWEB-v1.0.pdf
- Research: Midnight Blue https://www.midnightblue.nl/blog/multiple-rce-danfoss-aksm800a · Claroty Team82
  https://claroty.com/team82/research/freeze-the-controller-defrost-the-food-uncovering-vulnerabilities-in-danfoss-refrigeration-controllers
- Press: France 24 (Nov 9) https://www.france24.com/en/europe/20261109-iran-revolutionary-guards-behind-cyberattacks-on-supermarket-fridges-says-french-fm-barrot ·
  The Hacker News https://thehackernews.com/2026/11/second-wave-of-cyberattacks-hits.html ·
  BleepingComputer (EFS) https://bleepingcomputer.com/news/security/cyberattack-disrupts-blood-storage-refrigeration-systems-in-france ·
  24ur (Tolmin) https://www.24ur.com/novice/slovenija/hekerski-napad-na-hladilnike.html ·
  NPR via OPB https://www.opb.org/article/2026/11/03/hackers-target-fridges-in-israel-europe-and-the-u-s/ ·
  Stars and Stripes (commissaries) https://www.stripes.com/theaters/us/2026-11-04/cyber-attacks-commissary-freezers-23362522.html ·
  The Conversation https://theconversation.com/the-supermarket-fridge-hack-exposes-the-cracks-in-tech-vision-of-an-internet-of-things-296314 ·
  Bitsight https://www.bitsight.com/blog/supermarket-refrigeration-cyberattacks-data ·
  Cybersecurity News (counts, Oct 13) https://cybersecuritynews.com/danfoss-refrigeration-hack-exposed-hosts/
- Index only (tagged as lacking reliable references): https://en.wikipedia.org/wiki/2026_European_refrigerator_hacks

**User:** the cold-chain or facilities security lead at a retail, pharmacy or hospital chain that runs
legacy refrigeration controllers it cannot afford to replace.

---

## 1b. Competitive position (all 164 entries read on Dec 3)

- **No entry** covers refrigeration, cold chain, defrost, controller firmware or OTA updates.
- **Closest in pattern:** Blind Flange (BLOCK / HOLD / CLEAR on permit changes over a piping graph,
  rolled-back transactions, INCOMPLETE instead of guessing, 35 cases vs tag matching). The README must
  state the difference plainly: *fleet scale across many sites, contents-derived and time-based limits,
  bypass detection plus revert, and vendor updates, grounded in a real incident.*
- **Top tier by our reading** (not by judges: judging is Dec 12–16): Groundwork, Crosswalk, WAKE,
  Blind Flange, Slowest Link, Witness, Retraction Reach, Supersede, DutyPath, BrainPrint, whygraph.
  What they share:
  1. **Real systems or real data at scale.** Slowest Link stopped 20 real components of the OpenTelemetry
     demo shop. Retraction Reach uses all 62,431 Retraction Watch records. WAKE replayed 47 publicly
     reported incidents on real Linux and Docker.
  2. **Predictions committed before the experiment.** Slowest Link committed its predictions first, and
     Groundwork and BrainPrint sealed theirs with a hash. It's hard to argue with a result that was
     predicted in advance.
  3. **Baselines plus honest misses.** "39 of 40 predicted, 4 false alarms. The architecture diagram raised 91."
  4. **Value to Relate itself.** Witness found a real Relate bug and pinned down the release that fixed it.
     Groundwork evaluates on the relatedb/relate repo. The judges build Relate.
  5. **One clear opening scene with a number**, plus a judge tour.

---

## 2. What ColdGuard does: three ways in, one decision engine

| Way a change arrives | ColdGuard component | Outcome |
|---|---|---|
| Operator or remote command | **Gateway** (the only network path to controllers) | ALLOW / HOLD / BLOCK *before* it's applied |
| Direct login to the controller (bypass) | **Watchdog** (polls the actual controller state) | Detects drift, **REVERTs** it, raises an incident |
| Vendor firmware or config update | **Update gate** (compares what the update changes before install) | ALLOW / HOLD / BLOCK, plus enforced staged rollout |

Plus **exposure triage**: rank controllers by *what they put at risk*, not alphabetically.

Every decision has two parts:
- **Assessment status:** `COMPLETE` | `INCOMPLETE` (missing or stale state, so no guessing) | `ERROR`
- **Verdict:** `ALLOW` | `HOLD` | `BLOCK` | `REVERT` (watchdog only)

Each verdict carries the **graph path(s) that justify it** and **modelled time-to-harm** per batch.
A **break-glass override** for genuine emergencies (for example an iced coil) needs two approvers
who reach the unit through *independent* authority paths, plus a written reason. It is logged.

---

## 3. Graph schema (Relate)

### Nodes
| Label | Key properties |
|---|---|
| `Store` | id, name, country, city |
| `Rack` | id. A compressor pack shared by several cases |
| `Unit` | id, kind (chiller / freezer / cold_room), setpoint_c, state (cooling / defrost / off), temp_c, observed_at |
| `Controller` | id, firmware, internet_exposed, default_creds, last_seen |
| `ControllerModel` | name (e.g. "AK-SM 800"), advisory_ref |
| `Batch` | id, qty, value_inr, expires_on |
| `Product` | name |
| `Category` | name (chilled_food / frozen_food / vaccine / blood_rbc / plasma …) |
| `Requirement` | min_c, max_c, max_minutes_excursion, source_url |
| `Window` | maintenance / defrost window: days, start, end |
| `Person` | id, name |
| `Role` | name |
| `Vendor` | name |
| `Update` | id, version, signed_by, published_at |
| `Change` | id, kind (setpoint / defrost / param / firmware), param, from, to, source (gateway / direct / vendor), at |
| `Incident` | id, opened_at, pattern |
| `Evaluation` | id, status, verdict, inputs_hash, prev_hash, hmac, at. A keyed, chained audit record; `Checkpoint {store_id, seq, head_hash, ts, sig}` nodes are anchored outside the repo |

### Relationships
```
(Store)-[:HAS_RACK]->(Rack)-[:COOLS]->(Unit)
(Controller)-[:CONTROLS]->(Unit)
(Controller)-[:IS_MODEL]->(ControllerModel)
(Unit)-[:HOLDS]->(Batch)-[:OF]->(Product)-[:IN]->(Category)-[:REQUIRES]->(Requirement)
(Unit)-[:HAS_WINDOW]->(Window)
(Person)-[:HAS_ROLE]->(Role)-[:MAY_CHANGE {params}]->(Store|Rack|Unit)
(Person)-[:DELEGATED_BY {until}]->(Person)
(Person)-[:WORKS_FOR]->(Vendor)
(Update)-[:FROM]->(Vendor)
(Update)-[:TARGETS]->(ControllerModel)
(Update)-[:SETS {param, to}]->(ControllerModel)
(Update)-[:ROLLED_OUT_TO {stage, at}]->(Store)
(Change)-[:ON]->(Unit)
(Change)-[:BY]->(Person)
(Change)-[:VIA]->(Update)
(Change)-[:PART_OF]->(Incident)
(Evaluation)-[:OF]->(Change)
(Evaluation)-[:CITES]->(any node on an evidence path)
```

---

## 4. Checks. Each one is a graph question

| # | Check | Graph question | Why a flat rule misses it |
|---|---|---|---|
| C1 | **Contents limit** | Unit → Batch → Category → Requirement. Does the proposed setpoint or defrost push any batch past its limit within its allowed excursion time? | The limit comes from *what's inside*, and that changes daily |
| C2 | **Shared rack** | Unit → Rack → *other* Units → their Batches. Does the change on one case endanger its neighbours? | Neighbours aren't in the request at all |
| C3 | **Simultaneity** | Count units in defrost per Rack / Store / Region, including the proposal | Each request looks fine on its own |
| C4 | **Window** | Is the change outside the unit's `Window`? | (A flat rule can do this. Kept as a baseline component.) |
| C5 | **Authority path** | A valid Person → Role → MAY_CHANGE path to this unit, with delegation unexpired | Necessary but **not sufficient** |
| C6 | **Fleet correlation** | The same change pattern across many controllers or stores within minutes → one `Incident` | Today that is 140 separate unit alarms |
| C7 | **Update gate** | Update → SETS params → ControllerModel → Controllers → Units → Batches. Blast radius before install, safety parameters held for review, staged rollout enforced (1 store → 5% → all) | A signature says *who*, not *what it endangers* |
| C8 | **Exposure triage** | Exposed controllers with default credentials, ranked by stock value and criticality behind them | Plain asset lists aren't risk-ranked |

**How checks run:** each proposal is written into the graph **inside a transaction**. The checks run
before and after, then the transaction is **rolled back**. This separates risks the change *introduces*
from ones that *already existed*. An approval commits in a second transaction guarded by a store
revision, so a decision made against stale state is refused.

**Time-to-harm:** a simple first-order thermal model (parameters per unit kind, documented and labelled
*illustrative*) estimates the minutes until each batch passes its limit under a proposed or observed
state. "Stock at risk" and "stock saved" are computed from this, not asserted.

---

## 5. Real data vs synthetic (stated honestly in the README)

| Real (cited) | Synthetic (labelled) |
|---|---|
| Incident timelines, both waves | The fleet: stores, racks, units, batches |
| Affected controller models (CERT-FR) | Controller states and telemetry |
| Temperature requirements per category, sourced (loaded in `coldguard/policy_seed.cypher`): frozen ≤ −18°C, +3°C retail tolerance (89/108/EEC); red cells +2 to +6°C; **plasma ≤ −25°C (frozen)**; vaccines 2–8°C, alarm > 8°C for 10 h or ≤ −0.5°C for 60 min (WHO); UK chill ≤ 8°C; FDA 5°C, 4 h / 6 h TPHC | Thermal model parameters (ranges from published references where we can find them) |
| Defrost practice from manufacturers' public manuals | People, roles, vendors, updates |
| Incident patterns: SolarWinds-style signed malicious update, CrowdStrike-style faulty fleet push | |

We do **not** scan or touch any real device. ColdGuard is decision support, not a certified safety system.

---

## 6. Evaluation (the rigor that competes with the top entries)

**Scenario corpus (~40 cases):**
- *Attacks:* wave 1 replay (overnight defrost via direct login), wave 2 replay (multi-country),
  valid-admin push via the gateway at 2 AM, insider change outside the window, SolarWinds-style
  signed malicious update, CrowdStrike-style faulty fleet push, slow drift (one unit a night), and more.
- *Legitimate:* scheduled defrosts, a seasonal setpoint tweak within limits, a staged firmware rollout,
  an iced-coil emergency with break-glass, restocking a unit with a new category, and more.

**Compared systems:**
| System | Description |
|---|---|
| B0: today | Per-unit high-temperature alarm only (fires after warming) |
| B1: authority only | Valid credential or signature means allowed |
| B2: flat rules | Window + fixed per-unit ranges, no graph. This is the fixed-range baseline in the spirit of CPAC (ACSAC 2016); call it that, never a reimplementation of CPAC |
| **ColdGuard** | Full graph checks |

**Ablations:** ColdGuard without rack edges, without contents limits, and without fleet correlation.
This shows which graph links do the work.

**Metrics:** attacks blocked or reverted · legitimate changes wrongly held (**reported honestly**) ·
time to detect and revert · alerts per incident (140 vs 1) · modelled stock value at risk vs saved ·
batches that passed their limits.

**Trust in our own logic:**
- An independent plain-Python implementation of every check, compared against the Cypher on all
  cases and on randomly generated fleets
- Mutation tests: break each check on purpose and prove a test catches it
- Keyed (HMAC), forward-evolving chain of `Evaluation` records with signed checkpoints anchored outside the
  repo and a clean-close marker. `coldguard replay` proves decisions are *reproducible*; the external anchors
  prove the log is *authentic* up to the last checkpoint. State the residual risk after the last anchor.

---

## 7. Relate features used (each one *needed*)

- **Directory store at runtime + committed `.rl` snapshot.** One writer process writes `runtime/fleet_live/`;
  `build-fleet` writes `data/fleet.rl` directly, the single file you can hand to an auditor or insurer. (A `.rl`
  held by a writer blocks every other opener, issue #1137.) ✅ Day 1
- **Transactions** (Python, `autocommit=False` + `rollback()`) for dry-run checks, and revision-guarded
  approvals. Single-level, no savepoints; one connection per thread. ✅ Day 1
- **Quantified path patterns** in Cypher for rack, contents and authority traversals. ✅ Day 1
- **MCP server (read-only)**, `relate serve --mcp stdio --read-only --database PATH`: exposes only
  `read_cypher` and `get_schema`, so an ops agent can ask "can I push this?" but cannot write. ✅ Day 1
- **`relate serve --read-only=live`** on the directory store, so the dashboard follows the watchdog as it
  writes (refused for `.rl`).
- **WASM build** for the browser demo on GitHub Pages: it cannot open `.rl` files and has no transactions,
  so the page loads a committed Cypher seed script into an in-memory `RelateDb` and rebuilds it for each
  scenario. Test Chrome, Firefox and Safari; avoid quantified `ALL SHORTEST` with relationship predicates (#1253).

*Day 1 results: `docs/DAY1_RESULTS.md`.*

---

## 8. Architecture

```
            ┌───────────────┐      ┌──────────────────────────────┐
 operator → │   Gateway     │ ───► │  Simulated controller fleet   │ ◄── attacker (direct login)
            └──────┬────────┘      │  (HTTP-like API + thermal     │
 vendor   → ┌──────┴────────┐      │   model, default-cred flaw)   │
 update     │  Update gate  │ ───► └──────────────┬───────────────┘
            └──────┬────────┘                     │ polled
                   │          ┌───────────────┐   │
                   └────────► │ Decision core │ ◄─┘ Watchdog (REVERT)
                              │ (Cypher on    │
                              │  Relate dir   │ ──► Evaluation log (keyed chain,
                              │  store; one   │      anchored checkpoints)
                              │  writer)      │
                              └──────┬────────┘
              CLI · MCP (read-only) · dashboard (--read-only=live) · Browser UI (WASM + seed script)
```

The demo runs on one machine, but **over real local network protocols** (see §12): the attacker
script, operators and vendor actually send HTTP and Modbus/TCP requests to emulated controllers on
localhost. The gateway is a real proxy, not a function call.

**Stack:** Python with `relate-db==1.5.0` pinned (core, simulator, CLI, MCP), the Relate CLI v1.5.0, and
static HTML/JS with Relate WASM (UI). Releases ship every few days and a writable open migrates a store
forward, so check `pip index versions relate-db` before submission and upgrade only deliberately.

```
coldguard/
  data/fleet.rl              # committed graph, written by build-fleet (runtime store: runtime/fleet_live/, gitignored)
  web/fleet_seed.cypher      # same graph as a Cypher script, for the WASM browser demo
  data/devices.json          # what the emulated controllers know (no contents, no people)
  coldguard/
    schema.cypher  policy_seed.cypher  fleet.py  store.py  graphio.py  graphworker.py
    decide.py  harm.py  fleetchecks.py  gateway.py  watchdog.py  accounts.py  audit.py
    guardupdate.py  selfwatch.py  agent.py  aggregate.py  adapters.py  planted.py
    scenes.py  reproduce.py  cli.py
    sim/ (thermal, controller, emulator, plc, planted)   protocols/ (modbus, registers)
    evaluation/ (generate, run, soak, systems, truth, report, main)
  eval/scenarios/*.json  eval/results/  eval/rerun/  eval/SEAL.json
  plc/refrigeration.st      # the OpenPLC program
  web/ (index.html, app.js, coldguard.js, style.css, relate wasm)
  tests/  tools/  docs/
  README.md  JUDGES.md  LICENSE (Apache-2.0)
```

(The layout above was a plan until Dec 8; it now lists the files that exist.)

---

## 9. Build plan (reordered Dec 5 around the official rubric; see §18)

Order rule: **run-ability and the core use case first, then depth, then extras.** Every extra still ships;
it just never starts before the core scene works end to end. Every day ends with a working, committed,
pushed demo.

| Day | Date | Work | End-of-day tripwire |
|---|---|---|---|
| 1 ✅ | Dec 3–5 | **Done (`docs/DAY1_RESULTS.md`).** Project, git, private GitHub repo. Relate 1.5.0 (Python + CLI) and OpenPLC v3 installed and verified. Schema and policy seed. | — |
| 2 ✅ | Dec 5–6 | **Done (`docs/DAY2_RESULTS.md`).** **Zero-install core path.** Emulated controllers (HTTP supervisor + Modbus/TCP case controllers) driven by the benchmark-derived thermal model with ambient and heater terms. Fleet generator. `build-fleet` writes the committed `data/fleet.rl` and exports `web/fleet_seed.cypher`; the runtime directory store is loaded from that seed. `python -m coldguard demo` skeleton. | `pip install -e .` + one command starts a fleet on a clean venv |
| 3 ✅ | Dec 6 | **Done Dec 5 (`docs/DAY3_RESULTS.md`).** **The key scene, end to end.** Gateway (real HTTP/Modbus proxy, 12 operation classes, clean request rebuild, ceiling BLOCK). Decision core: dry run in a rolled-back transaction, C1–C5, C9, alarm integrity, verdict + status + evidence path + allowed range + time-to-harm. Contents-edge ablation switch. | Valid login → setpoint 20°C (below the controller ceiling) → harm path to red-cell batch → BLOCK; same replay with contents edges off → ALLOW. Setpoint 50°C → BLOCK by the ring-2 ceiling rule with or without the graph (so it can't show the graph's value). **Restock scene:** same unit, same person, same command (`setpoint 12°C`): BLOCK while U07 holds red cells, ALLOW after it is restocked with canned drinks, and no policy edit in between |
| 4 ✅ | Dec 7 | **Done Dec 5 (`docs/DAY4_RESULTS.md`; restart delay built as a 5-min floor on the controller's own min-off time).** **Explore and defend.** Watchdog (independent sensor, denial-of-view, REVERT / ESCALATE, restart delay, slow drift). C6, C7, C8, C10, C11, break-glass with disjoint approvers. Keyed audit chain with checkpoints; `coldguard why <verdict>`; read-only MCP config; **`coldguard precheck`** (verifies every Relate claim on the judge's machine). **JUDGES.md tour v1**, including the related-work block from `docs/RELATED_WORK.md` (plain language; claim the combination). **Agent scene:** a scripted MCP client playing an ops agent (no LLM or API key at runtime) asks the read-only MCP for U07's allowed range, gets BLOCK with the evidence path when it overreaches, then retries within range and is allowed. **Agent identities in the graph:** `(:Agent)-[:ACTS_FOR {until, ops}]->(:Person)`, so an agent's authority is a path through the human who delegated it, with an expiry and a list of operations narrower than the person's own. The gateway authenticates agents like people; C5 follows Agent → Person → Role → Store; contents still decide. The scene shows an agent blocked once its delegation expires, and blocked for an operation outside its list even when the person could do it. Python fleet aggregator (U4). | A stranger can follow JUDGES.md from clone to "why was unit 7 blocked?" in < 5 min |
| 5 ✅ | Dec 8 | **Done Dec 5 (`docs/EVALUATION.md`; held-out 11/11 in-scope harmful stopped, 87/93 sealed predictions right, OpenTimestamps-anchored).** **Evaluation.** Dev / held-out / generated scenario sets; benign soak; adaptive attacks; sealed bundle hashed and **anchored publicly before the run**; B0–B2 + no-guard (B2 = fixed-range baseline: report where it misses or false-holds and the graph doesn't); ablations; event-level metrics; honest misses. **Rig decision deadline.** | Results table + honest-misses table committed |
| 6 ✅ | Dec 9 | **Done Dec 5–6 (see "Day 6 status" below). Hardware rig dropped Dec 7; docker compose written, never run (no Docker here).** **Second tier and showcase.** Browser UI (WASM + seed script, recorded-verdict fallback; Chrome/Firefox/Safari). OpenPLC tier: Structured Text refrigeration program, adapter, `docker compose up`. Hardware rig integration. Multi-version runs (U5) and the issue #1137 Windows repro. | Browser demo live on GitHub Pages; OpenPLC store answers through the gateway |
| 7 ✅ | Dec 10 | **Done Dec 6–8 (see "Day 7 status" below).** **Hardening.** Mutation tests, planted-bug containment matrix, CI on 3 OSes including a clean-machine quick-start timer, water example, OpenPLC CVEs checked on NVD. **Draft Devpost submission saved. Screen recordings of every scene banked.** `tools/precheck.py` for the §10 checklist. Relate version-drift check. | CI green on 3 OSes; draft saved |
| 8 | Dec 11 | README first screen + **Devpost README template** (Use case · How it uses Relate: mode, why this mode, what the graph models · Setup and run · Where the data lives), related-work "Short" block from `docs/RELATED_WORK.md`, agent-safety framing, video (≤ 1:50; one recorded session with a real coding agent over MCP is optional), Devpost text, AI disclosure, **`relate` topic**, repo made public. **Final submit by 18:00 IST.** | Submitted |
| — | Dec 12 before 7:30 AM IST | Buffer only. | — |

**Day 6 status (Dec 5):** browser demo built (`web/`, `python -m coldguard web`; parity with the Python core in
605/605 cases; recorded-verdict fallback; Pages workflow ready, run at submission when the repo is public).
Tested in Chromium only so far: Firefox and Safari still to check. **OpenPLC tier done** (`plc/`): U07 on a real
OpenPLC Runtime v3 running `refrigeration.st` (hardware-in-the-loop with our thermal model), same behaviour as the
emulated controller (`tools/plc_parity.py`), and the gateway and watchdog work on it unchanged (`scene openplc`).
The docker compose recipe is written but not run (no Docker here). **Multi-version runs done (Dec 6,
[RELATE_VERSIONS.md](RELATE_VERSIONS.md)):** all eight releases 1.0.0–1.5.0 give the same 609 decisions, the same
evaluation on all four sets and 117/117 tests; #1137 reproduces on every release (`tools/relate_1137_repro.py`).
OpenPLC CVEs (§14) verified on NVD Dec 6 and checked against the pinned commit, not reproduced. **The hardware
rig (Pi, smart plug, sensor) was dropped on Dec 7; the demo is software only and OpenPLC is the real-system tier.**

**Day 7 status (Dec 8):** mutation tests 46 of 48 caught, M28 and M33 equivalent, rerun on the Dec 8 code with
the same result ([MUTATION.md](MUTATION.md)). Planted-bug matrix: 11 flaws, 10 stopped at the gateway, 11/11 caught
by the watchdog around it ([PLANTED.md](PLANTED.md)). CI green on Linux, Windows and macOS, including the timed
quick start and the `reproduce` job (run on `674529e`). Water example, OpenPLC CVEs, `tools/precheck.py` and the
Relate version check are done. Scene recordings are banked in `docs/recordings/`. Added on Dec 8: every safety limit
verified against its source, the second-source rule for stock (closes A07), and the thermal model checked against
ORNL, NREL and NIST ([VALIDATION.md](VALIDATION.md)). Still open: the video, the Devpost text, making the repo public
with its topics, and Pages.

---

## 10. Submission checklist (verified on relate.devpost.com, Dec 5)
Devpost's test: *judges should be able to clone it, run it, and see your graph without asking you anything.*
- [ ] Public GitHub repo with the topics **`relate`** (required) and `relate-neo4j-hackathon`
- [ ] README: use case · how it uses Relate (mode + why + what the graph models) · setup and run · where the data lives
- [ ] Persistent store committed (`data/fleet.rl`)
- [ ] Relate actually running in the code
- [ ] Demo video of 1–2 minutes, viewable without a login
- [ ] Store-mode answer in the README: a **directory store** for the single live writer (a `.rl` file is locked against every other opener while written, issue #1137) and a **single-file** `data/fleet.rl` snapshot for judges to inspect
- [ ] Project description: the use case and what connects to what
- [ ] Statement of the Relate capabilities, third-party tools and **AI tools used**
- [ ] No API keys needed (no LLM at runtime)
- [ ] An open-source license
- [ ] Honest limits section: synthetic fleet, illustrative thermal model, not a safety system

## 12. Top-3 upgrades (these override earlier sections where they conflict)

| # | Upgrade | Closes the gap with | Day-1 check |
|---|---|---|---|
| U1 | **Published thermal model, not a made-up one.** Use the supermarket refrigeration benchmark from the control-systems literature (Larsen et al., Aalborg University with Danfoss, ~2007). It models display-case air, goods and evaporator temperatures with published parameters. As published it has **no ambient coupling** (constant 3000 W load) and heats without limit with cooling off, so we use a **benchmark-derived model with two documented changes**: an ambient-coupled load Q = UA_amb·(T_amb − T_air) with UA_amb ≈ 140–182 W/K, and a defrost-heater term (~3.5 kW at 25°C ambient gives a ~50°C plateau). Stopping cooling alone only reaches ambient; 50°C needs heaters, i.e. defeated defrost termination. Time-to-harm is conservative (lumped goods respond in ~11 min). The incident timescale is unverified. | "Real data" (1) | Parameters from the mintOC reprint (https://mintoc.de/index.php/Supermarket_refrigeration_system, citing the Larsen et al. 2007 HYCON report); equations checked against the IFAC 2008 papers (Sarabia & de Prada; Sonntag et al.) and Leth et al. 2015 (which uses UA_wall-ref,max = 500, not 4000). Original paper: Larsen, Izadi-Zamanabadi & Wisniewski, ECC 2007, pp. 113–120 |
| U2 | **Real protocols.** Emulated supervisors expose an HTTP web interface (the real attack path) and case controllers speak **Modbus/TCP** (pymodbus). The gateway is a real proxy and the watchdog really polls. `coldguard attack wave1` sends real requests. | "Real systems" (1) | pymodbus works on Windows |
| U3 | **Sealed predictions.** Before any replay runs, seal a bundle: `eval/predictions.json` (verdict, which batches go past their limits, minutes to harm, per scenario × system × ablation), `analysis_plan.md`, and hashes of the scenario corpus, checks and scoring script. **Post the bundle hash somewhere third-party-timestamped** (a GitHub issue or release, or a Devpost update), because git timestamps are author-set. Then run and score: "predicted 37 of 40, 2 wrong, here's why", plus a "Transparent Changes" list, with anything added later labelled exploratory. | "Predicted in advance" (2) | — |
| U4 | **Edge-first, the way Relate is built to work.** Each store runs its own embedded Relate store (a directory store at runtime, snapshotted to a single `.rl` with `relate clone`) on its local box and **keeps protecting the store when the internet or cloud is down**. Fleet aggregation for cross-store correlation (C6) is a **ColdGuard Python job** that reads each store's snapshot read-only and MERGEs it into the fleet store on `(store_id, local_id)`, one transaction per store: Relate has no Relate-to-Relate sync (`pull`/`push` target Neo4j/Aura). `relate push` to a local `relate serve --http` is an untested experiment. | Relate's whole pitch, and the 30-point criterion | ✅ `relate clone` snapshot verified Day 1 |
| U5 | **Value to Relate.** Run the eval suite across several Relate releases. File a minimal repro for any bug or performance issue we hit in transactions, path patterns or WASM. Publish a short "lessons for Relate" note. | "Helps the judges' product" (4) | Install multiple versions side by side |
| U6 | **Honest misses section.** Every false hold, every missed attack, every model limit, in a table. | (3) | — |
| U7 | **Judge tour** (`JUDGES.md` + a demo page button): 6 Cypher questions with their real answers, plus "attack the store yourself" in the browser. | (5) | — |
| U8 | **One clear opening scene:** "Wave 1, replayed against a 40-store fleet: 9,312 alarms without ColdGuard. With it, 1 incident, 0 batches past their limits, ₹X of red cells and frozen stock kept safe." (Numbers come from the eval, never made up. Not insulin: unopened insulin tolerates 15–30°C for 28 days, so it only makes a headline if the scenario freezes it or passes 30°C.) | (5) | — |
| U9 | **Outside review (high value; ask now, replies take days).** A refrigeration technician, a food-safety officer or a hospital pharmacist reviews the scenarios and limits. Quote them by role. | Credibility | Ask around |

**Nothing is optional.** Everything in this document ships. Build order: core first (gateway, watchdog,
update gate, C1–C7 + C9, thermal model, real system in §14, planted and real bugs, sealed predictions,
eval, WASM, MCP, README, video), then C8, edge sync (U4), multi-version runs (U5), the hardware rig and
the water example. Extras are scheduled after the core, never dropped.

## 13. "Assume-buggy" design: bugs we can't see can't be reached, triggered, or cause harm

We never claim "unexploitable". We claim: *within the stated threat model, unknown bugs in legacy
controllers are unreachable, can't be triggered, or can't cause harm, and we show it with planted bugs.*

| Ring | Mechanism | Graph / Relate role |
|---|---|---|
| 1. Can't reach | Controllers sit on an isolated network segment. The gateway is the only entry. | **C9 Reachability proof:** the network is modelled as `(:NetNode)-[:ROUTES_TO]->`. A path query returns any route from `Internet` to a `Controller` that avoids `Gateway` (vendor modem, port forward, flat VLAN). |
| 2. Can't trigger | Allow-list of **12 operation classes** (in `policy_seed.cypher`): read status; setpoint; defrost start, schedule and **termination** (max time, end temperature); alarm limits and **notification**; users; config restore; firmware (→ C7); history-log clearing (treated as evidence destruction); raw Modbus/debug tools (deny by default). A setpoint at a controller's ceiling (50°C EKC 202, 110°C XR60CX) is an automatic BLOCK. Each field is validated. The gateway **rebuilds a clean request**, so raw traffic is never forwarded. | `(:Operation)-[:ALLOWED_FOR]->(:ControllerModel)`. Field bounds come from contents-derived limits. |
| 3. Can't cause harm | The watchdog judges the physical state from **independent sensors**, then reverts and alerts. | `(:Unit)-[:MONITORED_BY]->(:Sensor)`, where the sensor is not on the same controller. Units without one are flagged. |

**Hardening the guard itself (Relate features):** embedded with no listening database port · read-only opens
for MCP and the UI · `$param`-only queries (no Cypher injection) · dry runs in rolled-back transactions and
revision-guarded approvals (no approving against stale state) · Relate memory limits (bounds DoS) · policy
stored in the graph, so changing it is itself a RED change needing two independent approvers · a hash per
store file plus a keyed, externally anchored Evaluation log.

**Planted-bug evaluation** (our own emulator only): about 10 deliberate flaws, such as a hidden debug
endpoint, a login bypass, a command-injection field, an over-length crash, default credentials, and
unauthenticated Modbus writes. Report the results directly against the controller vs through ColdGuard,
split into unreachable / not forwarded / caught and reverted.

**Out of scope (stated in the README):** physical access in the store, a compromised gateway host,
tampering with both the controller and its independent sensor, and malicious firmware that our
pre-install comparison can't see.

## 14. Real system running (closes the gap with Slowest Link and WAKE)

**Level 1: real controller software (reproducible by judges).**
- **OpenPLC Runtime v3**, an open-source PLC runtime, run *unmodified*. **v3 is end of life and its repo
  is archived**, itself an example of the unpatchable-legacy problem. Pinned commit
  `b5d41356dab4aeadca0dd7ca64ba542f870b595d` (2026-04-04). Its real web UI is on :8080, and the default login
  `openplc/openplc` was **confirmed by our own Day 1 test** (the repo README doesn't state it), and it has a real Modbus/TCP
  server on :502. That's the same weakness class as the real attack (exposed web UI, default credentials).
- We write the **refrigeration control program** in IEC 61131-3 Structured Text: cooling control,
  defrost cycle, high-temperature alarm. Then we run several instances, one per "store".
- Attack replays hit the **real runtime** over real HTTP and Modbus. The ColdGuard gateway is a real
  Modbus/HTTP proxy, and the watchdog really polls the PLC's registers.
- **Real published vulnerabilities:** add OpenPLC v3's public CVEs to the planted-bug set, reproduced
  only against our own isolated container. Candidates found Dec 3 (confirm each on NVD and in the
  OpenPLC_v3 repo before use): **CVE-2021-31630** (logged-in command injection via the Hardware Layer page;
  the best known), CVE-2025-54962 (file upload via /edit-user), CVE-2025-13970 (CSRF),
  CVE-2026-14480 (file write via program upload), CVE-2026-28205 (auth bypass via API). Pick the ones
  that apply to the pinned commit. **Verified Dec 6: all five are on NVD and their code paths are in the pinned
  commit; none reproduced, and the gateway has no route to the interfaces they use ([PLANTED.md](PLANTED.md)).** GRFICS
  (USENIX ASE 2018) is precedent for a deliberately vulnerable OpenPLC testbed. Avoid `--privileged` in compose.
- Runs in WSL2 Ubuntu (already installed) or Docker. Judges get a `docker compose up`. v3 only: v4 has no
  web UI.
- Honest framing: *"a real, unmodified controller runtime with the same weakness class, not the Danfoss
  product."*

**Level 2: real physical rig (shown in the video).**
- A fridge or mini-fridge on a **smart plug with a local API** (Shelly or Tasmota), driven by OpenPLC.
- **An independent temperature sensor**: ESP32 + DS18B20 reporting to the watchdog (ring 3, "can't cause harm").
- The video shows it live: the attack cuts cooling, a real thermometer climbs, ColdGuard catches it and reverts.
- Equipment safety: ColdGuard enforces a **minimum compressor restart delay** (5 minutes, **our own
  engineering choice**: no manual recommends a value, and controllers ship with little or none: Danfoss
  EKC 202 c01/c02 default 0 min, Dixell XR60CX 1 min), so reverts never short-cycle the compressor.
- Use a certified smart plug, with no DIY mains wiring.

**Level 3: scale.** The many-store fleet uses emulated controllers driven by the published thermal model,
next to the real OpenPLC stores. Every result says which kind of store produced it.

## 15. Embedded engineering practices (Elecia White, *Making Embedded Systems*, 2nd ed.)

Cite the book in the README. Never copy its text or figures into the repo.

| Source | Practice | ColdGuard feature |
|---|---|---|
| Ch 10, Updating Code | Version and hash checks, signature verification before applying, a "lifeboat" fallback image, staged rollout | **C7 update gate** checks each one as a graph rule: `(Update)-[:SIGNED_BY]->(Key)`, `(Controller)-[:HAS_FALLBACK]->(Version)`, rollout stages. An update that would leave a controller with no fallback version is held. |
| Ch 6, State machines | Draw every state and transition, and handle every event in every state, including improper ones | **C10 Transition graph:** `(State)-[:CAN_GO_TO {event, min_interval_min}]->(State)` for Cooling / Defrost / Drip / Alarm / Safe. Commands asking for a transition that isn't allowed, or that comes too soon, are blocked. The OpenPLC Structured Text program implements the same diagram. |
| Ch 6, Watchdog | Service the watchdog in one place that proves all subsystems are running, never from a timer | **The guard watches itself:** its heartbeat only beats after the gateway, watchdog and graph have all completed a full cycle. If it hangs, it enters its fail-safe state. |
| Ch 3, Dealing with errors | Decide per subsystem between failing loudly and degrading gracefully, always fail safe, use a small standard set of error codes | **Fail-safe table:** guard down means the gateway fails closed (no changes pass) while controllers keep cooling at their last safe settings. Error codes align with Relate's exit codes. |
| Ch 10, Risk analysis | Adopt the attacker's view, assume the algorithm is known but not the keys, weakest link | Threat-model section (supports §13) |
| Ch 2, Designing for change | Adapter pattern, sandbox with scripted input replay | One controller-adapter interface (OpenPLC / emulator / future vendors). Scenario YAML files are the sandbox replay scripts. |
| Ch 10, Robust communication | Protocol version in every message, checksums / CRC / hashes | Store-to-fleet sync messages carry a version and a hash, alongside the keyed, anchored audit chain |
| Ch 3–8, Hardware | Sensors, timers, the processor's hardware watchdog | ESP32 + DS18B20 independent sensor firmware (§14, level 2) |

**Status (Dec 5):** built and tested (`tests/test_book.py`): C7 versions, hashes, downgrades and lifeboat
(`fleetchecks._firmware`); fail-closed gateway with standard error codes (`errors.py`, `/api/coldguard/health`,
CLI exit codes); the heartbeat (`selfwatch.py`); versioned, hash-checked sync messages (`aggregate.py`); the
adapter interface (`adapters.py`, used by the gateway). State machine C10 was built on Day 4. Still to come: the
OpenPLC adapter and Structured Text program (Day 6), the ESP32 sensor (rig decision). Chapter numbers checked
against the book's table of contents (Dec 5). One difference: the book's watchdog resets the processor; ColdGuard
fails closed and waits for a person, because restarting a guard into a possibly bad state is worse here.

## 16. Updating ColdGuard itself ("who guards the guard?")

SolarWinds Orion was itself an IT monitoring tool. Guards are prime targets, so ColdGuard's own updates pass through ColdGuard.

| Risk | Rule |
|---|---|
| Malicious or faulty ColdGuard release | `(GuardInstance)-[:PROTECTS]->(Store)`. Guard releases go through the **C7 update gate**: signed, staged rollout (1 store → 5% → all), never during an open `Incident`. |
| Bad release breaks the guard | Fallback version kept per store. **Automatic rollback** if the self-watchdog heartbeat (§15) fails after an update. |
| Update quietly weakens protection | **C11 Policy-weakening check:** compare the release's rules and checks with the current ones. Anything that removes a check or widens a limit is RED and needs two approvers with independent authority paths. Tightening passes. |
| Relate version upgrade | Relate migrates a store on its first writable open by a newer release, so: pin the version, snapshot with `relate clone` first, run the full eval on the new version (reuses U5), then roll out store by store. |
| Cloud or update server down | The store guard keeps running its current version offline. Protection never depends on getting an update. |

**Demo scene:** push "ColdGuard v1.1", which silently drops the shared-rack check (C2). ColdGuard holds its own update and shows the removed rule plus the batches it would have left exposed.

**Status (Dec 5):** built (`guardupdate.py`, scene `guard-update`). v1.1 without C2 is held, listing the 4
batches on shared racks at S1; the same manifest edited after signing is blocked on its hash; two approvers with
independent paths release it and S1 then runs 1.1, and the gateway really skips C2 there. v1.2 with a broken
decision timeout fails its known-answer self-test at the S2 canary and rolls back to 1.0 by itself. A release
signed by anyone but a security lead is blocked; an open incident at a target store holds it and no approval
overrides that. The Relate-upgrade row is a procedure, not code.

## 11. Same engine, other fleets (README table. Not built unless noted.)

Same schema shape: `Site → Equipment → Controller`, and `Equipment → contains → thing → requires → limits`.

| Area | Real precedent (verified Dec 3–5; sources in `docs/research/notes/precedent_incidents.md`) | What decides "safe" |
|---|---|---|
| Hospitals (**already covered**) | WannaCry 2017: ≥81 of 236 English NHS trusts affected; ~19,000 appointments cancelled (est.) (NAO) | Vaccine, insulin and blood fridges. Infusion dose limits. |
| **Water treatment** (small worked example, Day 7) | 2023: ≥75 Unitronics PLCs compromised, ≥34 in US water, with default or no passwords (CISA AA23-335A). 2026: PLC logic changes that in one case disabled shutdown and alarm logic (CISA AA26-097A). Not Oldsmar: the FBI could not confirm a cyber intrusion. | Chemical dose depends on water volume and flow |
| Building systems (HVAC) | Target 2013: attackers got in using network access held by its HVAC contractor (for billing and project management, not the HVAC controllers); 40M cards (CRS R43496) | Server room, museum and archive climate ranges |
| Power grid and solar | Ukraine 2015: ~225,000 customers lost power when attackers remotely opened breakers (CISA). 2016: Industroyer cut power to part of Kyiv for ~1 hour (ESET) | Frequency and load limits |
| Industrial safety | Triton 2017: malware on Schneider Triconex safety controllers at a Middle East petrochemical facility (FBI; don't name the country) | Process pressure and temperature limits |
| Farms | — | Barn ventilation for livestock, greenhouse climate |
| Research labs | (Equipment failures, not attacks) | −80°C freezers holding samples that can't be replaced |
| Vehicle fleets | Jeep 2015: precautionary recall of 1,416,832 vehicles after a researcher demo (NHTSA 15V-461). Kia 2024: dealer-portal flaw, fixed and never exploited | No install while moving, staged rollout for brake ECUs |

---

## 17. Pre-mortem: everything that can go wrong will (Dec 5)

Rule: every risk gets a **tripwire date** and a **pre-built fallback**. A fallback is not a cut. The full
version still gets built; the fallback only guarantees there is always something working to submit.

### A. Submission (losing here loses everything)
| Risk | Tripwire / mitigation |
|---|---|
| Devpost slow or down in the last hours | **Draft submission saved Dec 10. Final submit Dec 11 by 18:00 IST** (13.5 h before the deadline). |
| Video upload stuck processing, private, or > 2:00 | Script timed to 1:50. Upload Dec 11 morning as Unlisted; open the link in a private window to test. |
| Repo private, `relate` topic missing, store not committed | Submission checklist (§10) run by a script, `tools/precheck.py`, on Dec 10 and Dec 11. |
| Hackathon rules misread | Devpost overview read Dec 5 (§10 updated). **The user still reads the full rules page** (https://relate.devpost.com/rules) and notes anything that contradicts §10. |
| A judge who knows CPAC thinks we reinvented it | Cite CPAC/TSV first (README, JUDGES.md). Show the gap rather than argue it: the restock scene (Day 3) and the B2 fixed-range baseline (Day 5). Concede that hand-written context rules could encode contents. Our claim is that the graph derives those limits from live inventory, across racks and fleet, with path evidence. Low likelihood with this panel (§18). |
| Judges from the AI team see no agent | Agent scene and agent identities in the graph (`Agent -ACTS_FOR-> Person`, Day 4), and agent-safety framing (Day 8): agents get credentials too, and authority isn't enough for them either. Deterministic, no API key needed. Optional: a recorded session with a real coding agent in the video. |
| AI-tool or prior-code disclosure missing | Write the disclosure paragraph now, in the README skeleton. |
| Laptop failure or disk loss | Private GitHub repo now, pushed daily; made public only at submission. |
| Power or internet cut on the final night | Final submit happens a day early (above), so the last night is buffer only. |

### B. Relate
| Risk | Tripwire / mitigation |
|---|---|
| A new Relate release mid-week migrates the committed store | `relate-db==1.5.0` and CLI 1.5.0 pinned. Committed stores are only ever opened read-only or as temp copies. Check versions Dec 10. |
| `.rl` lock bites on a judge's machine | Tests and demo open a temp copy of `fleet.rl`. One writer process, ever. |
| WASM bugs (#1253, #1156) or browser differences | Avoid those query shapes. Test Chrome, Firefox, Safari by Dec 9. Pre-built fallback: the page replays recorded verdicts and paths from JSON if WASM fails to load. |
| Thread or fork hangs (#1227), slow hub nodes (#1163) | One DB thread behind a queue; spawn, not fork; keep per-node fan-out small. |

### C. OpenPLC and WSL
| Risk | Tripwire / mitigation |
|---|---|
| Our Structured Text program won't compile or Modbus is silent (Modbus answers only in RUN mode) | OpenPLC is Tier 2 and scheduled for Day 6; the core path runs on the emulators (done Day 2). Tripwire: if OpenPLC isn't answering Modbus through the gateway by end of Dec 9, ship Tier 2 as the documented `docker compose` recipe and keep the video on emulators. |
| Judges can't run WSL or OpenPLC | **The core demo never depends on OpenPLC.** `python -m coldguard demo` runs on emulators with zero extra installs; OpenPLC is via `docker compose up`. |
| The archived OpenPLC repo disappears | Commit hash recorded; Dockerfile builds from that commit; keep a local source tarball (GPLv3, kept outside our Apache-2.0 tree). |
| Ports 8080 / 502 already in use | Ports configurable; precheck reports conflicts. |

### D. Physics and data
| Risk | Tripwire / mitigation |
|---|---|
| The calibrated model gives implausible curves | Assumptions written next to every parameter; results labelled "benchmark-derived, illustrative"; the evaluation compares relative outcomes (with vs without guard), which survive parameter error. |
| A limit or citation turns out wrong | Every requirement carries its source string in the graph; one table to fix. |

### E. Evaluation
| Risk | Tripwire / mitigation |
|---|---|
| Results look too perfect, and judges distrust them | Sealed predictions include **predicted misses**; honest-misses table; out-of-threat-model scenarios that we expect to lose. |
| The benign soak shows many false holds | Report the number anyway, explain each in operator terms, and log any fix in "Transparent Changes". |
| Writing the held-out scenarios ourselves (circularity) | Freeze the checks first; write held-out cases from the threat model only; ask an outside person if one is available. |

### F. Demo and video
| Risk | Tripwire / mitigation |
|---|---|
| The live run fails while recording | Deterministic seeds; every scene is one scripted command; **screen recordings of every scene banked by Dec 10**. |
| Hardware rig parts late, or unsafe | Rig decision deadline **Dec 8**. Certified smart plug only, no mains wiring, ColdGuard's restart delay always on. If it isn't working by Dec 9, the video uses OpenPLC and the rig goes in the README as it stands. |
| The video tries to say everything | One opening scene with numbers from the eval (U8); everything else goes to JUDGES.md. |

### G. Safety, ethics, legal
| Risk | Tripwire / mitigation |
|---|---|
| Publishing exploit detail for the unpatched Danfoss flaw (CVE-2026-129713) | **No exploit code or payloads for any real vendor product.** Attacks are replays of documented *configuration* changes; real CVEs are exercised only against our own OpenPLC container. |
| Any traffic to a real device | Gateway and attacker scripts refuse non-local targets by default (allow-list of 127.0.0.1 / WSL / docker networks). |
| Secrets committed (`*.auth-token`, keys) | `.gitignore` already covers Relate tokens; precheck greps for keys before every push. |
| Claims a judge can falsify | Every number in the README links a source that was opened; anything unverified is labelled. |

### H. ColdGuard's own failure modes (the product must assume Murphy too)
| Failure | Designed behaviour |
|---|---|
| Gateway crashes | Fails **closed** for writes; reads still pass; controllers keep their last settings. |
| Watchdog dies | Self-heartbeat alarm; the gateway refuses writes while the watchdog is down. |
| Decision core errors or times out | Verdict status **ERROR → HOLD**, never ALLOW. |
| Contents data stale or missing | Status **INCOMPLETE → HOLD**, with "stock data N hours old" in the evidence. |
| Independent sensor dead or disagreeing | INCOMPLETE plus a denial-of-view incident; never silently trust the controller. |
| REVERT fails (attacker changed the login) | **ESCALATE** to a named person; keep retrying; never short-cycle the compressor. |
| Relate store corrupted | Restore from the last `relate clone` snapshot; the audit chain shows the gap. |
| Clock wrong on the gateway box | Checkpoints carry sequence numbers as well as time; windows (C4) use the store's clock with a skew check. |
| ColdGuard's own update is bad | C7 + C11 + automatic rollback (§16). |
| Both the controller and the sensor lie | Out of scope, stated openly, and in the evaluation as a predicted miss. |

### I. Time and process
| Risk | Tripwire / mitigation |
|---|---|
| Already ~1 day behind | Every day ends with a **working, committed demo** (main is never broken). Core order holds: gateway → checks → watchdog → eval → UI → extras. |
| Conversation context or a session is lost | All decisions live in the repo (`SCOPE.md`, `DAY*_RESULTS.md`); commit at the end of every chunk. |
| Token budget runs out mid-day | Work in chunks; each chunk leaves a runnable state and a results note. |

---

## 18. Judging lens (official rubric wording, Dec 5). This decides priority

**Panel (relate.devpost.com, Dec 5):** 8 Neo4j staff in product, developer relations and engineering (Hunger, Kollegger, Lyon, Hane, Lin, Smith, Reif, Chin). Their titles point to graphs and AI agents, not industrial control security. So: (1) the Relate story and clone-and-run matter most; (2) the agent angle matters, since the theme is *Context, Connected: agents that understand how your data connects*. The Neo4j announcement blog lists six equal criteria including "how fully you leveraged AI and agentic capabilities". Devpost's weighted rubric below governs, but show an agent anyway. (3) Explain the domain in plain words; don't assume ICS background.

| Criterion | Exact wording rewards | What ColdGuard must show | Projected |
|---|---|---|---|
| **Relate and connected context (30)** | How effectively the project uses Relate's graph relationships for its main use case, **and how easily judges can follow the instructions, run the project, and explore it, with Relate working as described** | Every verdict is a graph query with its path as evidence; ablations measure the graph's value. **Clone → first verdict in < 5 minutes with no WSL, OpenPLC or Docker.** JUDGES.md tour; CLI `why`; read-only MCP; committed `.rl`. `coldguard precheck` proves each Relate claim on the judge's machine. Only claim tested features. | 24–28 (≈18 if setup is fiddly) |
| **Functionality and completeness (25)** | How much of the **core use case** works | Core = change arrives → graph check → verdict with evidence → stock protected, across gateway, checks and watchdog. Extras score elsewhere. | 19–23 (≈12 if half-built) |
| **Usefulness (20)** | A real problem, an intended user, who benefits, **and whether the project shows this clearly** | Real 2026 attacks, an unpatched critical flaw, end-of-life models; named user (cold-chain security lead). Demo shows the benefit: batch saved, silenced alarm caught, value protected. | 18–19 |
| **Documentation and reproducibility (15)** | How clearly the README explains the project and how to try it | First screen: mission line, 3-sentence problem, GIF, copy-paste quick start. Quick start timed on a clean machine in CI. | 13–14 |
| **Creativity (10)** | An original idea **or an inventive way to use Relate** | Lead with the inventive uses: dry runs in a rolled-back transaction; the graph path as a verdict's evidence; policy in the graph so it guards itself; one store per site, merged read-only into a fleet view; read-only MCP so an AI can audit but never change; an agent that checks its allowed range before acting. Claim the combination, not the principle (CPAC protects the plant; ColdGuard protects what's in it). | 8–9 |

**Projected total:** ~83–92 if the core is finished and easy to run; ~75–82 with full scope but fiddly
setup. Run-ability is worth more than any single extra, which is why §9 puts it first.

**Two tiers in the README:**
- **Tier 1 (every judge):** `pip install -e .` then `python -m coldguard demo`; emulated fleet; committed
  `data/fleet.rl`; JUDGES.md tour; browser demo on GitHub Pages (no install at all).
- **Tier 2 (optional for the judge, not for us):** real controller software, `docker compose up` (OpenPLC v3),
  and the hardware rig in the video.
