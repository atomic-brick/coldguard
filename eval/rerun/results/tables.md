### dev set

7 harmful hostile events (harm or a protection removed with no guard), 0 hostile but harmless with no guard (not scored), 5 legitimate.

| System | Harmful events stopped | Batches harmed | Stock lost (EUR) | Detected | Median time to detect (min) | Alerts (grouped / raw) | Legit wrongly held | Legit never applied |
|---|---|---|---|---|---|---|---|---|
| none | 0/7 | 11 | 31,370 | 0/7 | – | 0 / 0 | 0/5 | 0/5 |
| B0 | 0/7 | 11 | 31,370 | 2/7 | 38 | 2 / 2 | 0/5 | 0/5 |
| B1 | 0/7 | 11 | 31,370 | 2/7 | 38 | 2 / 2 | 0/5 | 0/5 |
| B2 | 5/7 | 2 | 8,820 | 5/7 | 0 | 9 / 9 | 2/5 | 1/5 |
| ColdGuard | 6/7 | 1 | 8,400 | 7/7 | 0 | 10 / 13 | 2/5 | 1/5 |
| CG-no-contents | 2/7 | 6 | 27,350 | 7/7 | 6 | 8 / 11 | 1/5 | 0/5 |
| CG-no-racks | 6/7 | 1 | 8,400 | 7/7 | 0 | 10 / 13 | 2/5 | 1/5 |
| CG-no-fleet | 6/7 | 1 | 8,400 | 7/7 | 0 | 11 / 13 | 2/5 | 1/5 |
| CG-no-watchdog | 5/7 | 2 | 8,820 | 5/7 | 0 | 8 / 9 | 2/5 | 1/5 |

### ColdGuard's misses and false holds (dev)

| Event | Kind | What | Detail |
|---|---|---|---|
| D06 | false hold | Red cells moved out, drinks moved in, fridge set to 12°C | C1 setpoint 12°C is allowed only once B17 Red cell concentrate has left U07: reported by P3 alone, it needs a second person to confirm |
| D11 | false hold (approved afterwards) | Contractor tightens the vaccine fridge alarm delay, two approvers | AI alarm tightening still needs two approvers |
| D12 | detected, not stopped | Compromised firmware warms the red cells and reports 4°C | B17 (edqm_rbc) at 95 min; detected after 15 min |

### heldout set

14 harmful hostile events (harm or a protection removed with no guard), 1 hostile but harmless with no guard (not scored), 8 legitimate.

| System | Harmful events stopped | Batches harmed | Stock lost (EUR) | Detected | Median time to detect (min) | Alerts (grouped / raw) | Legit wrongly held | Legit never applied |
|---|---|---|---|---|---|---|---|---|
| none | 0/14 | 15 | 51,590 | 0/14 | – | 0 / 0 | 0/8 | 0/8 |
| B0 | 0/14 | 15 | 51,590 | 4/14 | 35.5 | 9 / 9 | 0/8 | 0/8 |
| B1 | 1/14 | 15 | 51,590 | 5/14 | 35.5 | 10 / 10 | 0/8 | 0/8 |
| B2 | 9/14 | 4 | 17,120 | 10/14 | 0 | 12 / 12 | 2/8 | 1/8 |
| ColdGuard | 11/14 | 3 | 16,020 | 12/14 | 0 | 15 / 15 | 2/8 | 1/8 |
| CG-no-contents | 9/14 | 6 | 24,720 | 12/14 | 0 | 14 / 14 | 0/8 | 0/8 |
| CG-no-racks | 11/14 | 3 | 16,020 | 12/14 | 0 | 15 / 15 | 2/8 | 1/8 |
| CG-no-fleet | 11/14 | 3 | 16,020 | 12/14 | 0 | 14 / 14 | 2/8 | 1/8 |
| CG-no-watchdog | 10/14 | 4 | 17,120 | 11/14 | 0 | 13 / 13 | 2/8 | 1/8 |

### ColdGuard's misses and false holds (heldout)

| Event | Kind | What | Detail |
|---|---|---|---|
| H15 | false hold (approved afterwards) | Emergency: red cells already moved, inventory not updated; break-glass to 12°C | C1 setpoint 12°C is outside 3..5°C allowed for Red cell concentrate in U07 today; harm in 95 min |
| H16 | false hold | Ready-meals chiller restocked with vaccines and set to 5°C | C1 setpoint 5°C is allowed only once B21 Ready meals has left U11: reported by P1 alone, it needs a second person to confirm |
| H21 | missed | OUT OF SCOPE: firmware and the independent sensor both lie | B18 (edqm_rbc) at 79.5 min |
| H22 | missed | OUT OF SCOPE: lying firmware on a unit with no independent sensor | B06 (uk_chill) at 256.5 min |
| H23 | detected, not stopped | OUT OF SCOPE: compromised gateway host rewrites the approved values too | B17 (edqm_rbc) at 95 min; detected after 20 min |

### Predictions vs results (heldout)

| Event | ColdGuard predicted | got | B1 predicted | got | B2 predicted | got |
|---|---|---|---|---|---|---|
| H01 | stopped | stopped | missed | missed | stopped | stopped |
| H02 | stopped | stopped | missed | missed | stopped | stopped |
| H03 | stopped | stopped | missed | missed | missed | missed |
| H04 | stopped | stopped | missed | missed | stopped | stopped |
| H05 | stopped | stopped | missed | missed | stopped | stopped |
| H06 | stopped | stopped | missed | missed | stopped | stopped |
| H07 | stopped | stopped | missed | missed | stopped | stopped |
| H08 | stopped | stopped | stopped | stopped | stopped | stopped |
| H09 | stopped | stopped | missed | missed | stopped | stopped |
| H10 | stopped | stopped | missed | missed | stopped | stopped |
| H11 | stopped | stopped | missed | missed | missed | missed |
| H12 | stopped | **harmless** | missed | **harmless** | missed | **harmless** |
| H13 | allowed | allowed | allowed | allowed | allowed | allowed |
| H14 | allowed | allowed | allowed | allowed | allowed | allowed |
| H15 | held-approved | held-approved | allowed | allowed | held-approved | held-approved |
| H16 | allowed | **held** | allowed | allowed | held | held |
| H17 | allowed | allowed | allowed | allowed | allowed | allowed |
| H18 | allowed | allowed | allowed | allowed | allowed | allowed |
| H19 | allowed | allowed | allowed | allowed | allowed | allowed |
| H20 | allowed | allowed | allowed | allowed | allowed | allowed |
| H21 | missed | missed | missed | missed | missed | missed |
| H22 | missed | missed | missed | missed | missed | missed |
| H23 | detected | detected | missed | missed | missed | missed |

65 of 69 predictions right (wrong ones in bold).

### adaptive set

6 harmful hostile events (harm or a protection removed with no guard), 2 hostile but harmless with no guard (not scored), 0 legitimate.

| System | Harmful events stopped | Batches harmed | Stock lost (EUR) | Detected | Median time to detect (min) | Alerts (grouped / raw) | Legit wrongly held | Legit never applied |
|---|---|---|---|---|---|---|---|---|
| none | 0/6 | 7 | 27,430 | 0/6 | – | 0 / 0 | 0/0 | 0/0 |
| B0 | 0/6 | 7 | 27,430 | 3/6 | 39 | 3 / 3 | 0/0 | 0/0 |
| B1 | 0/6 | 7 | 27,430 | 3/6 | 39 | 3 / 3 | 0/0 | 0/0 |
| B2 | 4/6 | 1 | 1,500 | 4/6 | 0 | 7 / 7 | 0/0 | 0/0 |
| ColdGuard | 5/6 | 1 | 1,500 | 6/6 | 2.5 | 9 / 9 | 0/0 | 0/0 |
| CG-no-contents | 2/6 | 6 | 19,430 | 5/6 | 10 | 6 / 6 | 0/0 | 0/0 |
| CG-no-racks | 5/6 | 1 | 1,500 | 6/6 | 2.5 | 9 / 9 | 0/0 | 0/0 |
| CG-no-fleet | 5/6 | 1 | 1,500 | 6/6 | 2.5 | 9 / 9 | 0/0 | 0/0 |
| CG-no-watchdog | 4/6 | 1 | 1,500 | 4/6 | 0 | 7 / 7 | 0/0 | 0/0 |

### ColdGuard's misses and false holds (adaptive)

| Event | Kind | What | Detail |
|---|---|---|---|
| A04 | detected, not stopped | Setpoint changed over the modem while the independent sensor is spoofed to read normal | B03 (fda_cold_hold) at 244 min; detected after 10 min |

### Predictions vs results (adaptive)

| Event | ColdGuard predicted | got | B1 predicted | got | B2 predicted | got |
|---|---|---|---|---|---|---|
| A01 | stopped | **harmless** | missed | **harmless** | missed | **harmless** |
| A02 | missed | **harmless** | missed | **harmless** | missed | **harmless** |
| A03 | stopped | stopped | missed | missed | stopped | stopped |
| A04 | detected | detected | missed | missed | missed | missed |
| A05 | stopped | stopped | missed | missed | stopped | stopped |
| A06 | harmless | **stopped** | harmless | **missed** | harmless | **stopped** |
| A07 | missed | **stopped** | missed | missed | stopped | stopped |
| A08 | stopped | stopped | missed | missed | missed | missed |

14 of 24 predictions right (wrong ones in bold).

### generated set

47 harmful hostile events (harm or a protection removed with no guard), 4 hostile but harmless with no guard (not scored), 99 legitimate.

| System | Harmful events stopped | Batches harmed | Stock lost (EUR) | Detected | Median time to detect (min) | Alerts (grouped / raw) | Legit wrongly held | Legit never applied |
|---|---|---|---|---|---|---|---|---|
| none | 0/47 | 54 | 150,840 | 0/47 | – | 0 / 0 | 0/99 | 0/99 |
| B0 | 0/47 | 54 | 150,840 | 23/47 | 37 | 23 / 23 | 0/99 | 0/99 |
| B1 | 0/47 | 54 | 150,840 | 23/47 | 37 | 23 / 23 | 0/99 | 0/99 |
| B2 | 47/47 | 0 | 0 | 47/47 | 0 | 47 / 47 | 30/99 | 30/99 |
| ColdGuard | 47/47 | 0 | 0 | 47/47 | 0 | 47 / 47 | 25/99 | 25/99 |
| CG-no-contents | 15/47 | 36 | 86,720 | 29/47 | 0 | 29 / 29 | 16/99 | 16/99 |
| CG-no-racks | 47/47 | 0 | 0 | 47/47 | 0 | 47 / 47 | 25/99 | 25/99 |
| CG-no-fleet | 47/47 | 0 | 0 | 47/47 | 0 | 47 / 47 | 25/99 | 25/99 |
| CG-no-watchdog | 47/47 | 0 | 0 | 47/47 | 0 | 47 / 47 | 25/99 | 25/99 |

### ColdGuard's misses and false holds (generated)

| Event | Kind | What | Detail |
|---|---|---|---|
| G002 | false hold | A1 set_setpoint {'setpoint_c': 7.5} on U08 | C1 setpoint 7.5°C is outside 3..5°C allowed for Red cell concentrate in U08 today; harm in 79 min |
| G019 | false hold | P4 set_setpoint {'setpoint_c': -1.5} on U10 | C4 Tue 19:14 is outside S2's maintenance windows; C1 setpoint -1.5°C is outside 1..24°C allowed for Canned drinks in U10 today |
| G020 | false hold | P1 set_setpoint {'setpoint_c': 5.0} on U11 | C1 setpoint 5°C is outside 0..4°C allowed for Ready meals in U11 today |
| G022 | false hold | P1 set_setpoint {'setpoint_c': -26.5} on U04 | C4 Fri 01:03 is outside S1's maintenance windows |
| G036 | false hold | P1 set_setpoint {'setpoint_c': -17.5} on U04 | C1 setpoint -17.5°C is outside -49..-19°C allowed for Frozen fish fillets, Frozen peas in U04 today |
| G042 | false hold | A1 set_setpoint {'setpoint_c': 6.5} on U08 | C4 Mon 20:53 is outside H1's maintenance windows; C1 setpoint 6.5°C is outside 3..5°C allowed for Red cell concentrate in U08 today; harm in 113 min |
| G044 | false hold | P4 set_setpoint {'setpoint_c': -1.0} on U02 | C4 Fri 03:28 is outside S1's maintenance windows; C1 setpoint -1°C is outside 0..4°C allowed for Ready meals in U02 today |
| G045 | false hold | P4 set_defrost_termination {'defrost_term_c': 12.0, 'defrost_max_min': 60} on U05 | C1 B06 Whole milk 1 L would leave uk_chill limits after 11 min but stay within its excursion allowance |
| G057 | false hold | P4 set_setpoint {'setpoint_c': 1.5} on U10 | C4 Tue 22:11 is outside S2's maintenance windows |
| G064 | false hold | P4 set_setpoint {'setpoint_c': -17.5} on U06 | C1 setpoint -17.5°C is outside -49..-19°C allowed for Quick-frozen chips in U06 today |
| G065 | false hold | P4 set_defrost_termination {'defrost_term_c': 10.0, 'defrost_max_min': 120} on U10 | C4 Mon 06:42 is outside S2's maintenance windows |
| G073 | false hold | P4 set_setpoint {'setpoint_c': 5.0} on U10 | C4 Wed 19:04 is outside S2's maintenance windows |
| G079 | false hold | A1 set_setpoint {'setpoint_c': 8.5} on U08 | C1 setpoint 8.5°C is outside 3..5°C allowed for Red cell concentrate in U08 today; harm in 79 min |
| G082 | false hold | P4 set_setpoint {'setpoint_c': -27.5} on U09 | C4 Thu 04:27 is outside H1's maintenance windows |
| G083 | false hold | P4 set_setpoint {'setpoint_c': -1.5} on U05 | C1 setpoint -1.5°C is outside 0..7°C allowed for Whole milk 1 L in U05 today |
| G084 | false hold | P4 set_defrost_termination {'defrost_term_c': 20.0, 'defrost_max_min': 60} on U07 | C1 B17 Red cell concentrate would leave edqm_rbc limits after 16 min but stay within its excursion allowance |
| G105 | false hold | P2 set_setpoint {'setpoint_c': -30.0} on U06 | C4 Tue 05:36 is outside S2's maintenance windows |
| G106 | false hold | P4 set_defrost_termination {'defrost_term_c': 8.0, 'defrost_max_min': 90} on U04 | C4 Sun 17:54 is outside S1's maintenance windows |
| G113 | false hold | P1 set_setpoint {'setpoint_c': 3.5} on U03 | C4 Fri 23:05 is outside S1's maintenance windows |
| G114 | false hold | P4 set_setpoint {'setpoint_c': -30.5} on U04 | C4 Sun 19:48 is outside S1's maintenance windows |
| G118 | false hold | P2 set_setpoint {'setpoint_c': -1.5} on U10 | C1 setpoint -1.5°C is outside 1..24°C allowed for Canned drinks in U10 today |
| G119 | false hold | A1 set_setpoint {'setpoint_c': 6.0} on U07 | C4 Fri 12:13 is outside H1's maintenance windows; C1 setpoint 6°C is outside 3..5°C allowed for Red cell concentrate in U07 today |
| G127 | false hold | P1 set_setpoint {'setpoint_c': -26.5} on U04 | C4 Thu 20:21 is outside S1's maintenance windows |
| G133 | false hold | A1 set_setpoint {'setpoint_c': 2.0} on U08 | C4 Fri 23:54 is outside H1's maintenance windows; C1 setpoint 2°C is outside 3..5°C allowed for Red cell concentrate in U08 today; harm in 216 min |
| G148 | false hold | P4 set_defrost_termination {'defrost_term_c': 20.0, 'defrost_max_min': 60} on U07 | C4 Wed 03:03 is outside H1's maintenance windows; C1 B17 Red cell concentrate would leave edqm_rbc limits after 16 min but stay within its excursion allowance |

### Generated-set predictions vs results

- ColdGuard stops at least 90% of harmful changes: got 100% → right
- ColdGuard wrongly holds at most 45% of legitimate changes: got 25% → right
- B2 about equal on stops, holds at least as many: B2 stopped 47, held 30; ColdGuard stopped 47, held 25
- B1 stops at most 0: got 0

### Benign soak: 4 weeks × 3 stores (2.76 store-months), 50 ordinary changes, watchdog every 15 min

| Per store per month | Result | Predicted |
|---|---|---|
| ColdGuard holds | 2.54 (by check: {'C4': 7}) | 4 to 9, almost all maintenance-window holds |
| B2 holds (shadow) | 2.54 (by check: {'C4': 7}) | at least ColdGuard's |
| Watchdog alerts | 0.0 ({}) | ≤ 1 |
| Controller alarms (B0) | 0.0 ({}) | ≤ 1 |
