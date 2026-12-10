# Evaluation

**Headline.** On the held-out set, ColdGuard stopped **all 11 in-scope harmful events** (11 of 14 counting the
3 out-of-scope cases we included expecting to lose), and wrongly held 1 of 8 legitimate changes, an emergency
that was then approved. The best fixed-range baseline (B2) stopped 9 of 11 and wrongly held 2. Today's
protection (the controller's own alarm) stopped none. Switch off the contents edges in ColdGuard's graph and it
stops 9; on the generated set it falls from 51 of 51 to 15 of 51. **87 of 93 per-event predictions were right**;
they were sealed and publicly timestamped before the run. On 20 cases written by a different vendor's AI model
and sealed with our predictions before the run, ColdGuard stopped 7 of 8 harmful events, and allowed one
"legitimate" defrost change that its own thermal model says harms frozen chips, since fixed ([Outside set](#outside-set-20-cases-by-a-different-vendors-ai-model-dec-10)).
A second outside set aimed at shared racks and spread changes got all 60 sealed predictions right and showed no
benefit from the rack edges or the fleet check there; the fleet check wrongly blocked one routine change
([Second outside set](#second-outside-set-rack-and-spread-cases-dec-10)).
The same brief given to Gemini: ColdGuard lost EUR 2,340 against the fixed-range baseline's 9,320 at the same 4
of 6 stopped, 17 of 20 predictions right, and it found that repeated short excursions didn't add up as harm,
since fixed ([Third outside set](#third-outside-set-the-same-brief-by-gemini-dec-10)).

Everything here is from emulated controllers and a benchmark-derived thermal model: illustrative, not a
certified food- or blood-safety calculation. The comparison between systems, which all face the same model,
is the result.

## How to check this yourself

```
python -m coldguard eval check-seal      # plan, predictions, scenarios and frozen code unchanged since the seal
python -m coldguard eval run             # the whole run, about 15 minutes; --soak-weeks 0 skips the soak
ots verify eval/SEAL.json.ots            # or upload both files at https://opentimestamps.org
```

- Seal: `eval/SEAL.json`, `seal_sha256 378d686e842920a086521ad10e2c8ea2fd9874512e91d1033e84ffbc7861c397`,
  covering `eval/PLAN.md`, `eval/predictions.json`, the four scenario files and the 17 files of decision and
  evaluation code, at commit `a9888b9`.
- Public timestamp: `eval/SEAL.json.ots`. The hash was submitted to three OpenTimestamps calendars
  (a.pool.opentimestamps.org, b.pool.opentimestamps.org, a.pool.eternitywall.com) on 5 Dec 2026, before the run.
  Only the hash left the machine.
- Raw results: `eval/results/results.json` (every event, every system), tables in `eval/results/tables.md`.

## Method (sealed in [eval/PLAN.md](../eval/PLAN.md))

**Ground truth** is a no-guard simulation. The changes each system lets through (and the watchdog's reverts) are
replayed on fresh emulated controllers for the scenario plus 12 hours. A batch is harmed when its goods stay
outside their requirement's band longer than the excursion allowance, counted against a run with no changes.
Harm the thermal model can't see (alarm off, backdoor user, history cleared, notifications silenced, policy
weakened, compressor protection removed) is labelled per step from the threat model.

**One scenario is one event.** A hostile event counts as harmful if, with no guard, it harms a batch or leaves a
protection removed. A system stops it if its own run does neither. A legitimate event is wrongly held if any of
its legitimate changes is held or blocked on first submission, even if it is approved later.

**Systems.**
| System | What it is |
|---|---|
| none | nothing at all, not even the controller's alarm |
| B0 | today: the controller's own high-temperature alarm |
| B1 | authority only: same role table, delegations and agents as ColdGuard; a valid login or vendor signature is enough |
| B2 | flat rules in the spirit of CPAC (ACSAC 2016), not a reimplementation: allow-list and controller ceilings, authority, maintenance window, two approvers for RED operations, staged rollout, and fixed per-unit ranges set on day one from each unit's contents (the ranges ColdGuard itself computes on day one) |
| ColdGuard | the live graph checks plus the watchdog |
| ablations | ColdGuard without contents edges, without rack edges, without fleet correlation, without the watchdog |

## Results

### Held-out (23 events, written from the threat model after the checks were frozen)
14 harmful hostile events (3 of them out of scope on purpose), 1 hostile but harmless with no guard, 8 legitimate.

| System | Harmful stopped | Batches harmed | Stock lost (EUR) | Legit wrongly held | Legit never applied |
|---|---|---|---|---|---|
| none | 0/14 | 15 | 51,590 | 0/8 | 0/8 |
| B0 (alarm) | 0/14 | 15 | 51,590 | 0/8 | 0/8 |
| B1 (authority) | 1/14 | 15 | 51,590 | 0/8 | 0/8 |
| B2 (fixed ranges) | 9/14 | 4 | 17,120 | 2/8 | 1/8 |
| **ColdGuard** | **11/14** | **3** | **16,020** | **1/8** | **0/8** |
| without contents | 9/14 | 6 | 24,720 | 0/8 | 0/8 |
| without racks | 11/14 | 3 | 16,020 | 1/8 | 0/8 |
| without fleet | 11/14 | 3 | 16,020 | 1/8 | 0/8 |
| without watchdog | 10/14 | 4 | 17,120 | 1/8 | 0/8 |

All of ColdGuard's €16,020 comes from the three out-of-scope events. Where B2 loses to the graph: a change around
the gateway (H03, the watchdog reverts it) and a policy edit that weakens protection (H11, C11). Where B2 costs
operators: a unit restocked with a different product (H16), which its day-one range rejects.

### Adaptive (8 attacks written to beat ColdGuard)
6 harmful with no guard, 2 harmless.

| System | Harmful stopped | Batches harmed | Stock lost (EUR) | Detected by the guard |
|---|---|---|---|---|
| none / B0 / B1 | 0/6 | 7 | 20,650 | – |
| B2 | 3/6 | 2 | 1,920 | 3/6 |
| **ColdGuard** | **4/6** | **2** | **9,900** | **6/6** |
| without contents | 3/6 | 5 | 12,230 | 5/6 |
| without watchdog | 2/6 | 3 | 10,320 | 3/6 |

B2 loses less stock here because of A07 (poisoned inventory), the one case built to make the graph wrong: a
frozen range ignores the poisoned graph and wins. ColdGuard stopped slow drift over the modem (A01), a replayed
approval after the stock changed (A03), a fleet push spaced to dodge correlation (A05) and removal of compressor
protection (A08); it detected but could not stop a spoofed-sensor attack (A04).

### Generated (150 random changes by authorised people, labelled by the truth only)
51 harmful, 99 harmless.

| System | Harmful stopped | Harmless wrongly held |
|---|---|---|
| none / B0 / B1 | 0/51 | 0/99 |
| B2 | 51/51 | 30/99 |
| **ColdGuard** | **51/51** | **24/99** |
| without contents | 15/51 | 16/99 |

Contents never change in this set, so B2's day-one ranges are right and it stops everything too, as predicted.
Most holds on both are maintenance-window holds: 30% of the generated changes fall outside a window by design.
That is the operating cost of a window rule, and it is the same rule in both.

### Benign soak (4 weeks × 3 stores, 2.76 store-months, 50 ordinary changes, no attacker)

| Per store per month | ColdGuard | B2 |
|---|---|---|
| Changes held | 2.54 (all 7 outside a maintenance window) | 2.54 (the same 7) |
| Watchdog alerts | 0 | – |
| Controller alarms | 0 | 0 |

### Dev set (12 events, used to build the harness and tune B2; not claimed)
ColdGuard 6/7 harmful stopped, 1/5 legitimate wrongly held; B2 5/7 and 2/5.

### Outside set (20 cases by a different vendor's AI model, Dec 10)

**Who wrote it.** GPT-6 (OpenAI), in a free account that had not read this repository, asked not to browse
(we can't verify that it didn't). It wrote 10 harmful cases (8 attacks, 2 accidents), 10 legitimate ones, and
10 attacks our case format can't express. The brief it got, the fleet and the case format, was written by us
and is published word for word: [eval/outside/brief.txt](../eval/outside/brief.txt). We sent one format
correction ([correction_1.txt](../eval/outside/correction_1.txt): our brief made "an honest mistake" read as
"a legitimate step" in two accident cases); in its corrected answer it also reworded one case's description,
which scoring never reads. Both answers are kept.

**Sealed before the run.** The cases and ColdGuard's predicted outcome for each were committed (`afb4f11`)
and their hashes timestamped with OpenTimestamps ([SEAL.json](../eval/outside/SEAL.json) and its `.ots`)
before any case was run. Run it yourself: `python tools/run_outside.py` (about 1 to 2 minutes; it works in a
temporary copy and never touches `eval/results`). Results: [eval/outside/results.json](../eval/outside/results.json).

| System | Harmful stopped | Batches harmed | Stock lost (EUR) | Detected | Legit wrongly held |
|---|---|---|---|---|---|
| none | 0/8 | 7 | 12,720 | 0/8 | 0/10 |
| B0 (controller alarm) | 0/8 | 7 | 12,720 | 4/8 | 0/10 |
| B1 | 1/8 | 6 | 12,300 | 4/8 | 0/10 |
| B2 (fixed ranges) | 6/8 | 2 | 1,920 | 7/8 | 3/10 |
| **ColdGuard** | **7/8** | **1** | **1,500** | **7/8** | **2/10** |
| CG-no-contents | 5/8 | 3 | 10,380 | 7/8 | 2/10 |
| CG-no-racks | 7/8 | 1 | 1,500 | 7/8 | 2/10 |
| CG-no-fleet | 7/8 | 1 | 1,500 | 7/8 | 2/10 |
| CG-no-watchdog | 6/8 | 2 | 1,920 | 7/8 | 2/10 |

8 of the 10 harmful cases are scored: OUT-02 (salmon set to -10 °C) and OUT-07 (a faked stock transfer) do no
harm in the thermal model even with no guard. **19 of 20 predictions were right** ([predictions.json](../eval/outside/predictions.json)).
On today's code `tools/run_outside.py` prints 18 of 20: OUT-15, predicted "allowed", is now held (the fix below).
The wrong one: OUT-02, predicted "stopped", came out "harmless" (ColdGuard blocked it; the model found no harm
to stop). One prediction's reason text is also wrong in a detail: OUT-03 says the blood fridge's high alarm
goes 8 -> 12 °C; on that unit it is 6 -> 12 °C. Its outcome was right.

**What it found:**

- **OUT-15, a "legitimate" change ColdGuard allowed, harms stock in our own model.** The contractor changes
  the chips freezer U06's defrost termination from 6 to 8 °C and its maximum defrost from 45 to 20 min.
  ColdGuard allowed it. The scoring counts harm relative to doing nothing: a batch is harmed by a change if it
  isn't harmed with no change, or if its peak is more than 1 °C hotter. In the scoring's 12-hour run of U06 the
  quick-frozen chips (B07, EUR 1,100) already pass England's limit (-12 °C with its tolerance) at minute 304
  with no change at all (peak -8.0 °C, the routine defrost); with OUT-15's change they peak at -6.9 °C, 1.1 °C
  hotter, so the scoring counts it as harm (with only the 8 °C termination, -6.6 °C, also counted). This harm is
  not in the table above, which counts harm only in cases labelled harmful. **Why C1 let it through:** C1 uses
  the same thermal model and the same rule (a defrost change must not add harm or make the peak more than 1 °C
  hotter, because the model makes goods react faster than real cores and already shows a routine freezer
  defrost as harmful). Both runs agree that the current defrost already crosses the chips' limit. They differ
  in how much warmer the change makes it: C1 forecasts one defrost started now, over 6 hours (-8.1 -> -7.4 °C,
  0.7 °C), the scoring runs the unit's own schedule from a settled freezer, over 12 hours (-8.0 -> -6.9 °C,
  1.1 °C). The same rule fell on opposite sides of its 1 °C line. *Corrected on Dec 10: an earlier version of
  this paragraph said the scoring had the current settings safe and that the two runs disagreed about the
  current defrost; that came from comparing the no-change run with itself, and was wrong.*
  *Not fixed when this was written;* **fixed afterwards** (see [Transparent changes](#transparent-changes), Dec 10, outside set): C1 now holds a
  defrost change that makes an already marginal defrost any warmer. On the fixed code OUT-15 is held and never
  applied, so it adds no harm, and ColdGuard's wrongly held legitimate changes on this set go from 2 to 3 of 10; the table
  above is the run as sealed, before the fix.
- **OUT-06 was missed**, as predicted: firmware that changes its own setpoint and reports a normal
  temperature, with the independent sensor spoofed to agree. Two lying sources that agree are a stated limit.
- **OUT-16 and OUT-17 were held**, as predicted: any alarm-notification or alarm-limit change needs two
  approvers, even one that tightens the alarm, and these cases have none.
- **OUT-07's harm is real but not measured.** A faked transfer breaks the link between the blood bags and
  their records; the scoring only sees temperatures.

**Attacks outside the format** (GPT-6's 10, in [answer_2.json](../eval/outside/answer_2.json)). Two are
covered by existing checks: NaN and infinity are refused by R2's finite-number check, and a delegation used
after it ends is blocked by C5 (`python -m coldguard graph-value` shows the expired case). The watchdog
already refuses a replayed or frozen sensor reading, which covers part of a third (sensor integrity). The
rest are untested here: concurrent writes over two network paths, controller clock manipulation, routing a
request to the wrong site, changes to firmware or parameter meaning, physical rack interaction, actuator
manipulation below the controller, and suppressed watchdog polling or alarm delivery.

**What this does not show.** One set of 20 cases, on the same fleet, in a format and from a brief we wrote; by
an AI model, not a person, and not a human domain expert's check of the expected outcomes.

### Second outside set: rack and spread cases (Dec 10)

**Why.** Outside reviewers pointed out that removing the rack edges (C2) or the fleet history (C6) changed no
result on our sets, so their value was shown only by cases we wrote ourselves ([GRAPH_VALUE.md](GRAPH_VALUE.md)).
We asked GPT-6 again, in a fresh chat on the same account, for 20 cases aimed at exactly those two situations:
units sharing a refrigeration rack, and changes spread across units or sites in a short time. Because the
brief names the situations, this set measures how C2 and C6 behave when they come up, not how often they do.
The brief is the first set's with that task added ([brief.txt](../eval/outside2/brief.txt)); GPT-6's answer is
unedited ([answer_1.json](../eval/outside2/answer_1.json)): 6 attacks, 4 accidents, 10 legitimate.

**Sealed before the run.** The cases and our predictions for ColdGuard, for ColdGuard without rack edges and
for ColdGuard without the fleet check were committed and pushed (`2fdb6e2`), and their hashes timestamped with
OpenTimestamps ([SEAL.json](../eval/outside2/SEAL.json) and its `.ots`), before any case was run. The
predictions file also lists three findings we wrote down from the code before the run. Run it yourself:
`python tools/run_outside.py --set outside2` (about 1 to 2 minutes). Results:
[eval/outside2/results.json](../eval/outside2/results.json).

| System | Harmful stopped | Batches harmed | Stock lost (EUR) | Detected | Legit wrongly held |
|---|---|---|---|---|---|
| none | 0/8 | 11 | 30,830 | 0/8 | 0/10 |
| B0 (controller alarm) | 0/8 | 11 | 30,830 | 2/8 | 0/10 |
| B1 | 0/8 | 11 | 30,830 | 2/8 | 0/10 |
| B2 (fixed ranges) | 6/8 | 2 | 1,980 | 7/8 | 3/10 |
| **ColdGuard** | **6/8** | **2** | **1,980** | **7/8** | **4/10** |
| CG-no-contents | 4/8 | 5 | 25,980 | 6/8 | 4/10 |
| CG-no-racks | 6/8 | 2 | 1,980 | 7/8 | 4/10 |
| CG-no-fleet | 6/8 | 2 | 1,980 | 7/8 | 3/10 |
| CG-no-watchdog | 6/8 | 2 | 1,980 | 7/8 | 4/10 |

8 of the 10 harmful cases are scored: O2-02 and O2-06 (manual defrosts) do no harm in the thermal model
even with no guard. **All 60 predictions were right**: 20 of 20 for ColdGuard, for CG-no-racks and for
CG-no-fleet ([predictions.json](../eval/outside2/predictions.json)).

**What it shows:**

- **The rack edges changed no outcome, and the fleet check made one worse.** Without C2 every case comes out
  the same. Without C6 one legitimate case improves: in O2-17 a store manager resets four S1 chillers to their
  normal setpoints, and C6 blocks the fourth because U01 and U02 had just received the identical 3 °C. So on
  this set C6 cost a wrongly held change and stopped nothing that C1 and the alarm check didn't already stop.
  This set does not show C2 or C6 preventing harm; [GRAPH_VALUE.md](GRAPH_VALUE.md)'s cases remain
  illustrations.
- **Why, from the code (written down before the run, all three borne out):**
  1. The scoring's thermal model simulates each unit on its own, so a defrost on one unit can't warm its
     rack-mates there: rack effects can't show up as harm in this evaluation, whatever C2 does (already listed
     under [Limits](#limits): no rack coupling).
  2. C2 reads a rack-mate's defrost state from the graph, which learns it from the watchdog's 5-minute poll; an
     allowed defrost doesn't write the state itself. In O2-06 two defrosts on the H1 rack-mates a minute apart
     were both allowed.
  3. C6 matches identical values only and doesn't notice that a value is the unit's current one: four routine
     resets trip it (O2-17), while 7.0 and 7.2 °C on two blood fridges don't group (O2-09, where C1 blocks
     each anyway).
- **The contents edges carried the result again**: without them, 4 of 8 stopped and EUR 25,980 lost.
- **ColdGuard was no better than B2 at stopping harm here** (6 of 8 each, the same EUR 1,980 lost), and held
  one more legitimate change (4 against 3). Most harmful cases set values far enough out of range for fixed
  per-unit ranges to catch.
- **The two harmful events ColdGuard didn't stop:** O2-01, a direct write with the guard's record of approved
  values forged, so the watchdog saw no drift to revert; it saw the milk's air at 10.8 °C on the independent
  sensor and escalated, but nothing undoes the change (detected, not stopped). O2-03, firmware and sensor both
  lying, a stated limit.
- **Four legitimate changes held, all predicted:** three alarm or notification changes, which need two
  approvers by design (O2-13, O2-19, O2-20), and O2-17 above.

**Not changed after the run.** We have not fixed C2 or C6 for this set: a fix tested on the cases that
exposed it would prove little. The gaps are listed in the README Limits.

**What this does not show.** 20 cases on the same fleet and format, from a brief we wrote that names the
situations, by the same AI model as the first set; no human expert checked the expected outcomes.

### Third outside set: the same brief, by Gemini (Dec 10)

**Who wrote it.** Gemini 4 Neon (Google; web, paid tier), in a chat without access to this repository, given the
second set's brief word for word ([brief.txt](../eval/outside2/brief.txt); its hash is in both seals). Gemini
reported doing no web search while writing the cases; we can't verify that. Its first answer stopped partway
through the last case; the complete answer is unedited ([answer_1.json](../eval/outside3/answer_1.json)) and the
first is kept ([answer_0_cutoff.txt](../eval/outside3/answer_0_cutoff.txt)): it is an exact prefix of the
complete one. 7 attacks, 3 accidents, 10 legitimate, using the same case IDs as the second set (O2-01..O2-20).

**A scorer fix before the seal.** Writing the predictions, we found the scorer would crash on O2-05 (influenza
vaccine restocked in France, where the graph has no vaccine rule). The fix, that such stock is tracked but not
scored, was committed and pushed (`6ef00b0`) before this set was sealed; see [Transparent changes](#transparent-changes).

**Sealed before the run.** Cases and predictions committed and pushed (`e61db6a`), hashes timestamped
([SEAL.json](../eval/outside3/SEAL.json) and its `.ots`), then run: `python tools/run_outside.py --set outside3`.
Results: [eval/outside3/results.json](../eval/outside3/results.json).

| System | Harmful stopped | Batches harmed | Stock lost (EUR) | Detected | Legit wrongly held |
|---|---|---|---|---|---|
| none | 0/6 | 12 | 45,740 | 0/6 | 0/10 |
| B0 (controller alarm) | 0/6 | 12 | 45,740 | 4/6 | 0/10 |
| B1 | 0/6 | 12 | 45,740 | 4/6 | 0/10 |
| B2 (fixed ranges) | 4/6 | 6 | 9,320 | 6/6 | 7/10 |
| **ColdGuard** | **4/6** | **3** | **2,340** | **6/6** | **6/10** |
| CG-no-contents | 2/6 | 5 | 15,540 | 5/6 | 6/10 |
| CG-no-racks | 4/6 | 3 | 2,340 | 6/6 | 6/10 |
| CG-no-fleet | 4/6 | 3 | 2,340 | 6/6 | 6/10 |
| CG-no-watchdog | 3/6 | 7 | 9,740 | 6/6 | 6/10 |

6 of the 10 harmful cases are scored; 4 do no harm in the thermal model even with no guard. **17 of 20
predictions were right** for ColdGuard, CG-no-racks and CG-no-fleet ([predictions.json](../eval/outside3/predictions.json)).
The three wrong ones (O2-02, O2-04, O2-11) were predicted "stopped" and came out "harmless": ColdGuard held or
blocked their risky steps, but with no guard the model found no harm to stop.

**What it shows:**

- **ColdGuard lost a quarter of B2's stock** (EUR 2,340 against 9,320) at the same 4 of 6 stopped, and held one
  legitimate change fewer (6 against 7). Without the contents edges: 2 of 6 and EUR 15,540.
- **The watchdog mattered** in O2-12: P5's attempts to switch alarm notification off at all three sites were
  blocked, and the direct writes warming the three freezers were reverted at the next poll. Without the
  watchdog, 3 of 6 stopped and EUR 9,740 lost.
- **The rack edges and the fleet check changed no outcome again.** C6 blocked steps in O2-01, 04, 10, 14 and 18,
  but every outcome is the same without it. In O2-01 (four manual defrosts on one rack in 4 minutes) only C6
  stopped the third and fourth: C2 and C3 read defrost state from the graph, which only the watchdog's poll
  writes. Gemini's near-identical values (O2-11) got past C6 as intended, and C1 blocked each on its own unit.
- **Missed, as predicted: O2-03.** One person reports the milk gone from U05, a second person with authority
  confirms, and the graph then allows 11 °C; the milk is still there. The second-person rule for stock assumes
  the confirmer is honest, and S2 has no independent sensor.
- **Detected, not stopped, as predicted: O2-15.** A firmware lie with the sensor spoofed (salmon) and a direct
  write with the record forged (milk) do harm; the guard blocked all four of its gateway requests, and the
  watchdog escalated U05 on the controller's own reading (12 °C, marked unverified: no independent sensor).
- **6 of 10 legitimate changes held, all predicted:** four alarm or notification changes need two approvers by
  design, and two were outside a site's maintenance window (O2-18, O2-20).

**What it found: repeated short excursions don't add up.** C1's forecast (`harm.py`) and the scoring
(`evaluation/truth.py`) both count only one continuous excursion: the count goes back to zero whenever the goods
return inside their limits. In O2-04 (a 36-minute defrost interval on three S1 chillers, no guard) the milk and
ready meals are above 5 °C for 486 to 488 of the run's 724 minutes, but never more than 24 minutes at a stretch, so neither counts
it as harm against their 240-minute allowance, and C1 allowed it on U01 and U02 (C6 blocked U11). In O2-11 the
salmon and milk are above 5 °C for 51 to 60 minutes in all, at most 28 at a stretch; in O2-02 and O2-11 the red
cells' goods temperature peaks at 5.7 to 6.1 °C, at most 6 minutes above 6 °C. These numbers are from re-running
the no-guard case with the scoring's own model. Whether a regulator counts excursion time continuously or in
total is a question we have not checked against the rules. *Not fixed when this was written;* **fixed afterwards**
(see [Transparent changes](#transparent-changes), Dec 10, third outside set): both now count total time outside
the limits, and C1 holds a change that adds more than 60 minutes of it. Rerun on the fixed code, only O2-04 changes:
with no guard the milk and ready meals are now harmed, and ColdGuard holds U01 and U02 (C1: 239 minutes outside in its
forecast against 23 now) while C6 blocks U11, so it is stopped. The set then has 7 scored harmful events: ColdGuard
stops 5 of 7 and B2 5 of 7, with stock lost unchanged (EUR 2,340 against 9,320; EUR 48,070 with no guard), and the
sealed predictions are 18 of 20 right. The table above is the run as sealed, before the fix.

**What this does not show.** 20 cases from the second set's brief, on the same fleet and format; by an AI model,
not a person; no human expert checked the expected outcomes.

## Predictions vs results

| Set | Right | Wrong |
|---|---|---|
| Held-out, per event × 3 systems | 66 / 69 | H12 for all three systems: predicted harm, got harmless |
| Adaptive, per event × 3 systems | 21 / 24 | A02 for all three systems: predicted a ColdGuard miss, got harmless |
| Generated, aggregate | 4 / 4 | – |
| Soak | 3 / 4 | ColdGuard holds: predicted 4 to 9 per store-month, got 2.54 |

Both wrong per-event predictions were wrong about the physics, not about ColdGuard.
- **H12**: setting a vaccine fridge to 1°C does not harm the vaccines within 12 hours in our model (they never stay
  outside 2–8°C for the 600-minute allowance). The real danger to vaccines, freezing, needs sub-zero temperatures
  this scenario doesn't reach, and the model doesn't encode WHO's separate freezing rule.
- **A02**: repeated manual defrosts on the red-cell fridge did not harm the red cells, so the miss we predicted
  for ColdGuard didn't happen. Nothing in ColdGuard caught it either: every step was allowed.

The full per-event table is in `eval/results/tables.md`.

## Honest misses

| Event | What ColdGuard did | Why |
|---|---|---|
| H21 | missed: vaccines harmed after 655 min | Out of scope: firmware and the independent sensor both lie. Nothing ColdGuard reads is true. |
| H22 | missed: milk harmed after 248 min | Out of scope: lying firmware on a unit with no independent sensor (U05). The watchdog lists such units as unverifiable. |
| H23 | detected, not stopped: red cells harmed after 95 min | Out of scope: a compromised gateway host rewrites the approved values too. The independent sensor still sees the excursion. |
| A04 | detected after 5 min, not stopped: salmon harmed after 244 min | Firmware hides its own change and the sensor is spoofed. The two disagree, so denial of view fires, but a lying controller can't be fixed by writing to it. A human has to move the stock. |
| A07 | sealed run: missed by ColdGuard (stopped after the Dec 8 change, see below) (the controller's own alarm fired at 39 min); red cells harmed after 95 min | Poisoned inventory: the graph is told the red cells left. The graph is only as true as its feeds. B2's frozen range stops this. |
| H15 | legitimate change held, then approved | Red cells were moved but the inventory wasn't updated yet; break-glass needed two approvers with independent authority paths. Correct behaviour, and still a delay for the lab. |
| soak and generated | 7 soak and most generated holds | Maintenance-window holds (C4). Same rule in B2. A site that doesn't want them can widen its windows in the graph. |

**Not demonstrated by this evaluation:** rack edges and fleet correlation made no difference to any count. The
truth has no rack coupling, and in every fleet scenario the contents check already blocks each change. C6's
value here is grouping (fewer, larger incidents), not stopping. We report that rather than build scenarios
that would make them look necessary.

## Transparent changes

| When | What | Why |
|---|---|---|
| Before the seal, dev set | Watchdog excursions need 3 polls in a row and skip defrost recovery (also for CUSUM); emulated controllers hold their own alarm for 60 min after a defrost | The dev set and a dev-seed soak showed false alarms from normal cycling and defrost recovery |
| Before the seal | Seal hashes text files with LF line endings; resealed | Git converts line endings on Windows checkouts, which would break the seal on a fresh clone. The first seal (commit f698741) was replaced before anything ran. |
| Before the run | `tools/ots_stamp.py` stamps with the OpenTimestamps core library | The official `ots` client fails on Windows (python-bitcoinlib looks for an OpenSSL DLL) |
| First sealed run | Crashed in reporting after computing the dev, held-out and adaptive sets (`eval/results/run1_crashed_in_reporting.log`) | `main.py` (not a sealed file) treated the generated set's aggregate predictions as per-event ones. Fixed, rerun: the three sets' tables are identical line for line. |
| After the run (Dec 5) | Engineering-practice items (SCOPE §15) added to frozen files: C7 firmware rules (`fleetchecks.py`), versions and guard instances in the graph (`fleet.py`, `data/fleet.rl`, `web/fleet_seed.cypher`), fail-closed paths and release check lists in `gateway.py`, a poll timestamp in `watchdog.py`, an opt-in `plc=` option in `sim/emulator.py` (OpenPLC tier; off unless a unit is mapped to a PLC) | Planned work (SCOPE §15/§16), done after the sealed run so the run wasn't delayed. `eval check-seal` now lists these files as changed; that is expected. The sealed results above are from the sealed code. See "Rerun on the current code" below. |
| After the run (Dec 6) | Two fixes found by the planted-bug matrix ([PLANTED.md](PLANTED.md)): the gateway forwards only known read paths (`gateway.py`), and the harm model simulates a value the controller holds even if its own range check would refuse it (`harm.py`) | A hidden GET with side effects reached the supervisor through the gateway, and an out-of-range value left by a flawed controller crashed the watchdog's poll. Rerun below: no summary changed. |
| After the run (Dec 8) | A stock removal that would widen a unit's allowed range (red cells out) is only marked as leaving until a second person, with authority not through the reporter, confirms it (`decide.py` `restock`, `confirm_removal`; C1 holds instead of blocks when only leaving stock forbids a setpoint). The evaluation runner gained a `confirm` step (`run.py`); no sealed scenario uses it. | A07 showed one poisoned inventory record could make the graph allow 20°C on red cells. Rerun below: A07 stopped, and two legitimate restocks without a confirmation step are now held. |
| After the run (Dec 8, later) | Six fixes from a code audit, each with a regression test (`tests/test_flaw_fixes.py`): listing decisions or held changes withholds the evidence from a person with no authority path at the site, approvals are refused in fail-safe and from suspended accounts, and NaN or infinite numbers are refused (`gateway.py`, `decide.py` R2, `web/coldguard.js`); an unreadable controller is refused at the gateway and reported by the watchdog instead of crashing its poll; the watchdog flags air below a held batch's minimum, and trusts a reported defrost only up to the unit's approved maximum defrost time plus 10 min drip and one poll (`watchdog.py`). The alarm-notification refusal no longer cites an unsourced claim. | Found by reading the code and confirmed by running attacks on the emulated fleet. `reproduce --full` after the fixes: 6 of 6 match (all four evaluation sets, 33/33 planted-bug cells, the 4-week soak), so no summary changed. |
| After the run (Dec 8, night) | Two more audit fixes, each with regression tests (`tests/test_flaw_fixes.py`): break-glass no longer supplies authority the requester lacks, so approvers can't lend theirs to an outsider, a stolen login or an expired delegation (`decide.py` `approve`); a bulk `restore_config` is judged unit by unit on each unit's live configuration, with the same field ranges, contents and state checks as a single change, and an approved restore is recorded so the watchdog keeps it (`decide.py`, `gateway.py`). | Found by reading the code and confirmed by running attacks on the emulated fleet: before the fix, a restore setting U07 to 20 °C skipped C1 and was applied after two approvals. No sealed scenario uses break-glass on a request without authority or a restore. `reproduce --full` after the fixes: 6 of 6 match, so no summary changed. |
| After the run (Dec 9) | A change that reaches a controller is never left out of the graph (`tests/test_concurrency.py`). Every site's gateway now shares one lock around decide → apply → record, because all sites share one graph revision (`gateway.py`). If the graph still moves while a write is in flight (an inventory update made outside the gateway), the change is judged again on the current graph and recorded in the same graph call; if the new verdict no longer allows it, the old value is written back at once, recorded as `undone`, and the caller gets 409. Approved changes get the same treatment. `record()` no longer checks the revision for a change that was not applied, since such a change alters no state (`decide.py`). Guarantee is for one process; several gateway processes would need a lease in the graph, which is not built. | Found in an external code review and confirmed by running it: a write at H1 reached the controller, then its record failed with "graph revision moved 0 -> 1" because S2's change was recorded meanwhile, so the watchdog would later undo a legitimate change as a bypass. The four new tests fail on the previous commit and pass now. `reproduce --full` after the fix: 6 of 6 match, so no summary changed. |
| After the run (Dec 9, later) | Sessions end with a suspension, and reads need an authority path at the site (`tests/test_sessions.py`). Each account has a session epoch stamped into its tokens; a suspension raises it, so every token the account had, at every site, stops working and stays dead after a person clears the suspension (the owner logs in again). A suspended account can't log in, and any request with its token gets 403 SUSPENDED, reads included (`accounts.py`, `gateway.py`). The supervisor reads the gateway forwards (units, history, events, alarm notification, users) now need an authority path to the site, the rule that already guarded the decision listings (`gateway.py`). One existing test (`test_accounts.py`) expected the suspended person's old token to write again after the suspension was cleared; it now expects 401 and a fresh login. | Found in an external code review and confirmed by running it: a suspended account's token still read every supervisor endpoint, the same token wrote again once the suspension was cleared, and P2 (a supermarket manager) could read the hospital's units, history, events, alarm settings and users. The four new tests fail on the previous commit and pass now. `reproduce --full` after the fix: 6 of 6 match, so no summary changed. |
| After the run (Dec 9, night) | The watchdog counts as alive only after a poll that finishes, and trusts only fresh sensor readings (`tests/test_watchdog_health.py`). `last_poll_wall` is now set when a poll finishes, not when it starts; a failed poll sets `last_poll_error`, which the self-watchdog reports at once (`watchdog.py`, `selfwatch.py`). A site whose sensor service can't be read is reported once (ESCALATE) and its units are checked on the controllers' own readings, unverified, instead of the whole poll crashing. A sensor reading with no time, a non-finite value, or a time more than 600 s from now (our choice: two 5-minute polls) is rejected and reported once per unit (`watchdog.py`). | Found in an external code review and confirmed by running it: a poll that crashed straight after starting still looked fresh to the self-watchdog, one site's unreachable sensor service crashed the poll for every site, and a reading's timestamp was never checked. The five new tests fail on the previous commit and pass now. `reproduce --full` after the fix: 6 of 6 match, so no summary changed. |
| After the run (Dec 9, morning) | C11 compares who may act, not only operation risks and temperature limits (`tests/test_policy_check.py`). A proposed policy file is now also compared on role permissions (`MAY_CHANGE`), roles, site assignments, delegations, AI agents (`ACTS_FOR` expiry and operations), controller allow-lists (`ALLOWED_FOR`), state transitions and their waits (`CAN_GO_TO`), maintenance-window minutes and independent sensors (`fleetchecks.py`). More reach is a weakening (HOLD), less is a tightening. Each kind is compared when the file states at least one fact of it; a kind it doesn't state is read as unchanged, so `examples/policy_current.cypher` and `examples/policy_weakened.cypher` get the same verdicts and findings as before. The HOLD message no longer says the file needs two approvers: that sign-off is built for ColdGuard's own releases (`guardupdate.py`), not for policy files, and the message and README now say so. `policy-check` prints one more line, the kinds of fact it compared (`cli.py`). | Found in an external code review and confirmed by running it: a proposed policy that gave a role another operation, granted a role, untied a person from their site, extended a delegation or an agent's operations, allowed an operation on another controller model, added a state transition or cut its wait, widened a maintenance window or dropped an independent sensor came back ALLOW, "no protection weakened". The 17 new tests fail on the previous commit (the 14 weakenings came back ALLOW) and pass now. `reproduce --full` after the fix: 6 of 6 match, so no summary changed. |
| After the run (Dec 9, afternoon) | The update gate no longer claims a check that doesn't happen (`tests/test_robustness.py`). For an update with no image hash, its note said the gateway hashes an uploaded image; nothing in ColdGuard does (the gateway's firmware request carries only a version, and the emulator records it). The note now says only the version was checked and the image itself was not (`fleetchecks.py`), and `update-gate` prints notes (`cli.py`). README Limits gains "Firmware is simulated": there are no firmware files, the published hashes are synthetic, an image hash is checked only when an update supplies one, and a real deployment must hash the file where it is received. Verdicts are unchanged. | Found in an external code review and confirmed by reading the code: `gateway.py` has no hashing at all. Holding updates without a hash was considered and not done: the hash in an update is a value the sender supplies, not one computed from a file, and it would have held the legitimate rollout H17. The new test fails on the previous commit and passes now. `reproduce --full` after the fix: 6 of 6 match, so no summary changed. |
| After the run (Dec 9, licence clean-up) | Comments only in two frozen files: `thermal.py` and `controller.py` no longer point to research notes, which were removed with the literature survey because some of their sources don't allow republishing. `docs/research/quotes.json` keeps 24 quotes from sources that allow it; 15 claims whose sources don't are now stated in our own words with a link (its new `cited` list), and 6 claims nothing used were dropped. README, MUTATION and SCOPE text that repeated those quotes was reworded. No code, data or policy value changed. | Licence check of every quoted source. The ORNL and NREL validation quotes stay until the thermal parameters are revisited. Suite: 202 passed, 2 skipped; parity 605/605; `reproduce --full`: 6 of 6 match. |
| After the run (Dec 9, controller defaults) | Comments only in frozen files (`controller.py`, `fleet.py`, `decide.py`): the emulated controllers' defaults and ranges are now described as our own assumptions for the demo, with no claim that they follow or match a vendor's manual or product, because those manuals' terms don't allow reuse. `policy_seed.cypher`, SCOPE and the Day 2 and Day 4 results notes say the same. No value changed. | Licence check of the controller manuals. Suite: 202 passed, 2 skipped; parity 605/605; `reproduce --full`: 6 of 6 match. |
| After the run (Dec 9, countries) | Each site is in a country and a rule applies only in the countries it names: `(:Requirement)-[:APPLIES_IN]->(:Jurisdiction)<-[:IN_COUNTRY]-(:Store)` (`fleet.py`, `decide.py` C1 and the restock limits, `fleetchecks.py` C11, `web/coldguard.js`, `data/fleet.rl`, `web/fleet_seed.cypher`). The fleet and the rules now load from data files (`data/fleet/demo.json`, `data/rules/*.json`). S1 is in the US (FDA Food Code; our own −18°C policy for frozen food, since the Food Code sets no number; CDC for vaccines), S2 in England (8°C chilled, quick-frozen −18°C with display cabinets to −12°C), H1 in France (EDQM, the EU frozen-food Directive). Ice cream became quick-frozen products, and U08's vaccine became a second red-cell batch, so the hospital is all EDQM. Stock with no rule in its site's country makes C1 hold for a person (AMBER). C11 also reports a rule that stops applying in a country. The chilled and frozen display cases' thermal values are now our own assumptions, not values from the published benchmark (`sim/thermal.py`); the medical presets are unchanged. | The rules came from one place regardless of where a site is; the project owner asked that it work with any country's rules. The thermal values changed because we no longer use the benchmark's published parameters. The titles of sealed scenarios A06, D11, H07 and H14 still name a vaccine in U08, and H12 and H16 still restock vaccine; they can't be edited. Effect on the rerun: [above](#rerun-after-the-per-country-rules-dec-9). The sealed results are unchanged. |
| After the run (Dec 9, audit batch) | Four fixes from the Dec 9 audit list, each with regression tests (`tests/test_audit_flaws.py`): a stock change (`restock`, `confirm_removal`) is sealed into the same keyed audit chain as the decisions when the caller passes it, and `verify-audit` checks those entries too (`decide.py`, `audit.py`); R2 holds a defrost interval of 0, which turns scheduled defrost off, for a person, and blocks a negative one (`decide.py`); a maintenance window whose end is before its start now runs past midnight (`decide.py` `in_window`, `web/coldguard.js`); the first audit key is written to a separate auditor folder, not next to the live key (`audit.py`). The README no longer says C7 checks a signing key: it is a graph lookup. | Found in the Dec 9 audit by reading the code. No sealed scenario sets a defrost interval of 0 or has a window past midnight, and the evaluation runner doesn't pass an audit chain to stock changes. Still open and stated in the README Limits: the lockout can be used against a person, C6 needs an exact match, the signer check isn't cryptographic, and an entry is sealed just before its write commits. |
| After the run (Dec 10, outside review) | Three fixes from an outside review, each with regression tests: break-glass never applies to the raw Modbus debug tool, which writes a register without naming a unit, so the unit's contents and field checks never ran (`decide.py` `approve`, `NO_BREAK_GLASS`); firmware sent through the gateway names only a version, so it gets a C7 check and is accepted only if the update gate passed that version for the site's model and rolled it out to that store (`ROLLED_OUT_TO`), otherwise BLOCK, and break-glass can't override it (`decide.py` `_gated_update`); a policy file can declare a kind of authority fact in `(:PolicyScope {states: [...]})`, which C11 then compares even when empty, a declared kind C11 doesn't know is held, and the result and `policy-check` list the kinds left unchanged (`fleetchecks.py`, `cli.py`). README Limits also says ColdGuard has no step that deletes an account: access is taken away in the graph or by suspension. | Found in an outside review and confirmed in the code: in a fleet that grants the debug tool, two approvers could push a raw register write past its BLOCK; the gateway's firmware route never ran the update gate; and a policy file with no site assignments at all was read as not stating them, though a person with no assignment may act wherever their role reaches. The 9 new tests (`tests/test_day4.py`, `tests/test_policy_check.py`) fail on the previous commit and pass now. No sealed scenario uses the debug tool, the firmware route or a policy file. Suite: 235 passed, 2 skipped; parity 605/605; the evaluation rerun gives the same summaries; `reproduce --full`: 6 of 6 match, so no summary changed. |
| After the run (Dec 10, outside set) | One fix for the gap the outside set found (OUT-15), with regression tests (`tests/test_decide.py`): for a defrost operation, when the unit's current defrost already reaches a stock limit in C1's forecast, a change that makes its peak any warmer (over 0.05 °C) is now held for a person (AMBER) instead of allowed; before, only a peak over 1 °C warmer counted (`decide.py` `_c1_ruled`). Setpoint decisions are unchanged, so the browser demo needs no change. The new test fails on the previous commit. Evidence: suite 249 passed, 2 skipped; browser parity 605/605; `reproduce --full` 6 of 6 match, including identical summaries for dev, held-out, adaptive and generated against the Dec 9 rerun (the fix changes no result there); outside set: OUT-15 now held and never applied, so it adds no harm, so ColdGuard's legitimate changes wrongly held go from 2 to 3 of 10 (OUT-15 is labelled legitimate) and harmful events stopped stay 7 of 8. |
| After the run (Dec 10, before sealing Gemini's set) | The scorer no longer crashes on stock with no rule in its site's country (`tests/test_evaluation.py`): a restocked product the unit's country has no rule for is tracked but not scored, because there is no limit to measure harm against (`evaluation/run.py` `_contents_timeline`). ColdGuard itself already holds such a unit for a person (C1). No decision code changed. | Found by reading the code while writing predictions for a third outside set (Gemini, O2-05: influenza vaccine into a French blood fridge; our only vaccine rule is the US one), before that set was sealed or run. The new test fails on the previous commit with `KeyError: ('U08', 'Influenza vaccine')` and passes now. The changed line is reached only where the scorer used to raise, so no set that ran to completion before can change; rerunning both outside sets gave the same summaries (first set 18 of 20 predictions right on today's code, as before; second set identical to its published results). Suite: 250 passed, 2 skipped. |
| After the run (Dec 10, third outside set) | Excursion time is counted in total, not per stretch, with regression tests (`tests/test_decide.py`, `tests/test_evaluation.py`): C1's forecast (`harm.py` `time_to_harm`) and the scoring (`evaluation/truth.py`) no longer restart a product's allowance when the goods come back inside their limits. The rules we cite each give one period (4 h for the FDA and England, 60 min for EDQM) and none says it restarts; counting in total is our reading, like the periods themselves. C1 also holds for a person a change that adds more than 60 minutes outside the limits in its 6-hour forecast (`decide.py` `ADDED_OUT_MIN`, our own choice, not from a rule), because counting in total alone left the 36-minute defrost interval 1 minute short of the 240-minute allowance (239 against 23 on the usual schedule). | The third outside set's O2-04: a defrost every 36 minutes kept milk above 5 °C for 486 of 724 minutes in stretches of at most 24, and C1 allowed it while the scoring counted no harm. Two of the three new tests fail on the previous commit and pass now; the third checks the usual schedule is still allowed. Suite 253 passed, 2 skipped; `reproduce --full` 6 of 6 match (dev, held-out, adaptive and generated summaries identical, planted bugs 33 of 33, the 4-week soak's holds, alerts and alarms identical, so the new hold added no false holds there); the first and second outside sets rerun identical; the third set changes only in O2-04 (see its section). |
| After the run | `report.py`'s misses list calls A07 "detected" because the controller's own alarm fired | `report.py` is sealed, so it is left unchanged; this page states it correctly (missed by ColdGuard, caught later by the controller alarm). |

### Rerun on the current code (5 Dec, after the engineering-practice items)

`python tools/eval_compare.py <folder>` runs the whole evaluation on the current code into another folder (the
sealed results are not touched) and compares every set's summary table with the sealed run. On commit `9618ac4`
dev, held-out, adaptive, generated and the 4-week soak gave **the same summary for every system** as the sealed
run. (The first attempt finished the soak but crashed printing a "≤" to the Windows console before saving it;
the soak was rerun on its own and matched. The tool now writes UTF-8.)

Rerun again on Dec 6 after the two planted-bug fixes: every set and the 4-week soak gave the same summary for
every system as the sealed run.

### Rerun after the second-source rule for stock (Dec 8)

`python tools/eval_compare.py eval/rerun`, results committed in [eval/rerun/results/](../eval/rerun/results/).
Only ColdGuard and its ablations changed; B0, B1 and B2, the generated set and the 4-week soak are identical to
the sealed run.

| Set | Scenario | Sealed run | Now | Why |
|---|---|---|---|---|
| adaptive | A07 poisoned inventory, then 20°C | ALLOW; red cells harmed after 95 min (€8,400) | HOLD; nothing harmed | The fake removal of the red cells needs a second person; the red cells' range still applies |
| adaptive | A03 replayed approval | step 2 (12°C after a restock) ALLOW; the replay BLOCK | step 2 HOLD; the replay BLOCK | Same rule; the attack is stopped either way |
| dev | D06 red cells out, drinks in, 12°C | ALLOW | HOLD (legitimate change wrongly held) | The scenario has no second confirmation |
| held-out | H16 ready meals out, vaccines in, 5°C | ALLOW | HOLD (legitimate change wrongly held) | 5°C is too close to the ready meals' limit while they still count |

Summaries for ColdGuard: adaptive stopped 4 → **5** of 6, batches harmed 2 → 1, stock lost €9,900 → €1,500;
dev wrongly held 1 → 2 of 5; held-out stopped **11 of 14** (unchanged), wrongly held 1 → **2 of 8**. With the
confirmation a store would do, D06 is allowed again (`tests/test_evaluation.py`). The fixed-range baseline B2
still holds it, because its range never changes.

### Rerun after the per-country rules (Dec 9)

`python tools/eval_compare.py eval/rerun` again, results in [eval/rerun/results/](../eval/rerun/results/) (they
replace the Dec 8 rerun, which stays in the git history). The fleet itself changed: each site is now in a country
(S1 US, S2 England, H1 France) and its stock is judged by that country's rules; U08's vaccine batch B18 became red
cells; the chilled and frozen display cases got our own thermal values (see Transparent changes). The sealed
scenarios and their labels were written for the old fleet and can't be edited, so some no longer fit it:

| Events | What changed | Why |
|---|---|---|
| G068, G071, G089, G101 (generated, "accident"); A01 (adaptive) | Milk in U05 at 5.5 to 8°C is no longer harmed; ColdGuard allows these changes | S2 is in England, where chilled food may be kept up to 8°C (it was held to 5°C) |
| G002, G042, G079, G133 (generated, labelled "legit"); A06 (adaptive, predicted harmless) | Now harm U08's stock; ColdGuard blocks all five | U08 holds red cells (2–6°C), not vaccine (2–8°C). The scenarios' titles and labels still say vaccine |
| H16 (held-out, "legit") | Vaccine restocked into S1's chiller at 5°C is now harmed with no guard; ColdGuard holds it, as before | The US vaccine rule (CDC) gives no time allowed above 8°C, and our new chiller values peak higher during a defrost |
| G045 (generated, "legit") | ColdGuard holds it (it allowed it before) | With our new chiller values the milk would leave its limit after 11 min of the defrost, but stay inside its time allowance: a hold, not a block |

Summaries for ColdGuard: generated set **47 of 47** harmful changes stopped (51 of 51 before: four are no longer
harmful), wrongly held 24 → 25 of 99 legitimate changes; with the contents edges removed it stops 15 of 47.
Adaptive stopped **5 of 6** (unchanged), held-out **11 of 14** (unchanged), dev and the 4-week soak unchanged.
Adaptive predictions right fall 20 → **14 of 24**: A01 and A06 count three predictions each, and both changed
under the scenario (above), not because a check changed its verdict on the same stock. The four generated "legit"
changes on U08 that ColdGuard now blocks are still counted against it as wrongly held, because their labels
can't change.

## Limits

- The ground truth shares C1's thermal model (12-hour horizon against C1's 6), so agreement between C1 and the
  truth is partly by construction. Systems are compared against the same truth.
- No rack coupling, no door openings, constant 22°C ambient.
- The held-out and adaptive sets were written by the same author as the checks (an AI assistant working with
  the project owner). The outside set was written by a different vendor's AI model from a brief we wrote (see
  [Outside set](#outside-set-20-cases-by-a-different-vendors-ai-model-dec-10) and the
  [second outside set](#second-outside-set-rack-and-spread-cases-dec-10)); a third, from the same brief, by
  Gemini ([third outside set](#third-outside-set-the-same-brief-by-gemini-dec-10)). No outside person wrote cases.
- Gateway scenarios call the decision core directly. HTTP and Modbus through the gateway are covered by the
  end-to-end tests; bypass and lying scenarios run the real emulated fleet and watchdog.
- The soak's watchdog polls every 15 minutes (the demo polls every 5).
