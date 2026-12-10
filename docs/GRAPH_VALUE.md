# What each relationship adds

`python -m coldguard graph-value` (about 30 s) judges one change per check twice, with the same decision core
([decide.py](../coldguard/decide.py)) on a fresh copy of the demo graph: once with the whole graph, once without
one kind of knowledge. **9 of 9 verdicts change** when their relationship is taken away.
[tests/test_graph_value.py](../tests/test_graph_value.py) pins every verdict below, so this page can't drift
from the code.

**What "without" means.** For contents, racks, fleet history, authority and maintenance windows, the core's own
experiment switches (`ablate`), the same ones the evaluation's ablations use. For the country rule, the
`APPLIES_IN` and `IN_COUNTRY` edges are deleted from the copy. ColdGuard then holds the change for a person
instead of guessing a rule, so "without" is HOLD there, not ALLOW.

**What this is not.** These are illustrations we wrote, one per check, to show each relationship at work. They
are not evaluation results. In the sealed evaluation ([EVALUATION.md](EVALUATION.md)), removing the contents
edges changed the outcomes most: 51 of 51 harmful changes stopped became 15 of 51 on the generated set. In the
Dec 10 rerun, removing the rack edges (C2) or the fleet history (C6) changed no count of changes stopped, harm
done or legitimate changes held on the held-out, adaptive or generated sets; without the fleet history the
held-out set raised one alert fewer (15 to 14), because C6 groups related alerts. A second outside set, 20
cases by GPT-6 aimed at shared racks and spread changes, didn't show them preventing harm either: without C2
no outcome changed, and C6 wrongly blocked one routine change
([EVALUATION.md](EVALUATION.md#second-outside-set-rack-and-spread-cases-dec-10)). The same brief given to Gemini
gave the same answer: C6 blocked steps in five cases, but no outcome changed without C2 or C6
([third outside set](EVALUATION.md#third-outside-set-the-same-brief-by-gemini-dec-10)). The cases below show what
those two relationships catch when their situation comes up.

| Check | The change | With the whole graph | Without | Without that knowledge |
|---|---|---|---|---|
| C1 contents | Contractor P4's stolen login sets blood fridge U07 to 20 °C, inside the maintenance window | **BLOCK**: C1 Contents limit: setpoint 20°C is outside 3..5°C allowed for Red cell concentrate in U07 today; harm in 95 min (`U07 -> B17 -> Red cell concentrate -> blood_red_cells -> edqm_rbc -> FR`) | without the contents edges | **ALLOW**: all checks passed |
| C1 country rule | Store manager P1 sets milk chiller U01 in Ohio (US) to 7 °C | **BLOCK**: C1 Contents limit: setpoint 7°C is outside 0..4°C allowed for Whole milk 1 L in U01 today; harm in 247 min (`U01 -> B01 -> Whole milk 1 L -> chilled_food -> fda_cold_hold -> US`) | without the country edges | **HOLD**: C1 Contents limit: B01 Whole milk 1 L: the graph has no temperature rule for this product in US, so a person must decide |
| C1 country rule | Store manager P2 sets milk chiller U05 in Leeds (England) to 7 °C | **ALLOW**: all checks passed | without the country edges | **HOLD**: C1 Contents limit: B06 Whole milk 1 L: the graph has no temperature rule for this product in GB-ENG, so a person must decide |
| C2 shared rack | Store manager P1 starts a defrost on chiller U01 while U02, on the same rack and holding ready meals, is already defrosting (2 of the store's 5 units, so the site-wide rule C3 doesn't object) | **HOLD**: C2 Shared rack: shares rack R1 with U02, already in defrost and holding B02 (`U01 -> R1 -> U02 -> B02`) | without the rack edges | **ALLOW**: all checks passed |
| C6 fleet pattern | The same setpoint, 4 °C, sent to a third unit within 30 minutes (U01, U02, then U03) | **BLOCK**: C6 Fleet correlation: the same set_setpoint {"setpoint_c": 4.0} reached 2 other unit(s) at 1 site(s) in 30 min: a fleet pattern (`U03 -> U01 -> U02`) | without the fleet history | **ALLOW**: all checks passed |
| C5 authority | Supermarket manager P1, with a valid login, changes the hospital's blood fridge U07 (5 °C) | **BLOCK**: C5 Authority path: P1 has no authority path to set_setpoint at H1 | without the authority paths | **ALLOW**: all checks passed |
| C5 delegation expiry | Night supervisor P6 uses a delegation from P1 that ended on 31 Dec 2026 | **BLOCK**: C5 Authority path: P6 has no authority path to set_setpoint at S1 | without the authority paths | **ALLOW**: all checks passed |
| C5 AI agent | AI agent A1 changes U07 after its delegation from P3 expired | **BLOCK**: C5 Authority path: agent A1's delegation from P3 expired on 2026-12-31 | without the authority paths | **ALLOW**: all checks passed |
| C4 maintenance window | Lab manager P3 changes U07 on Sunday at 02:00, outside H1's maintenance windows | **HOLD**: C4 Maintenance window: Sun 02:00 is outside H1's maintenance windows | without the maintenance windows | **ALLOW**: all checks passed |

**Read across a row:** the same person, the same command, the same moment. Only the graph's knowledge differs.
With the whole graph, each verdict names the check that decided it and, where there is one, the path it
followed. Without that relationship every other check still runs and none objects; in the two country rows
the HOLD comes from C1 itself, which won't guess a rule it can't find.
