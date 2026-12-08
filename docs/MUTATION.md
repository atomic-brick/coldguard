# Mutation tests

**Result: 46 of 48 faults caught. The other 2 are equivalent mutants: faults that can't change
any decision, so no test can catch them. That is 46 of 46 faults that can change behaviour.**

Run it: `python tools/mutate.py` (about 1.5 h with 3 jobs; `--resume` continues a run that was stopped).
Raw results: [mutation.json](mutation.json).

## What this measures

A mutant is the decision core with one deliberate fault in it, for example a check that returns GREEN where it
should return RED. If the tests can't tell the difference, they wouldn't notice that fault in real code either.
We follow the mutation analysis of Xu and Shrestha's work on testing XACML access-control policies
([SACMAT '22](https://par.nsf.gov/servlets/purl/10376450)): mutants are made "by seeding faults into the policy
according to a fault model", and "A mutant is said to be killed if at least one test fails". A mutant that
survives is either a gap in the tests or functionally equivalent to the original.

**The faults.** 48 hand-written mutants: 45 in
[decide.py](../coldguard/decide.py) (the checks) and 3 in
[harm.py](../coldguard/harm.py) (time to harm). Their operators:

| Operator | Fault | Count |
|---|---|---|
| CRE | a check's effect changes: RED or AMBER becomes GREEN, or RED becomes AMBER | 12 |
| RER | a check, or one path in a query, is removed | 9 |
| RTT | a WHERE guard is removed, so the rule applies to everything | 10 |
| CRC | how check outcomes combine into a verdict changes | 3 |
| BND | a boundary moves: `<` becomes `<=`, a limit shifts | 11 |
| PLM | a variable-length path gets longer or shorter | 3 |

CRE, RER, RTT and CRC are XACML operators from that paper. BND and PLM are our own additions: boundaries
(dates, windows, minutes, degrees) and path lengths are where a graph-based guard is most likely to be wrong.

**Three independent ways to catch a fault:**
- **tests:** the test suite (without the OpenPLC and browser tests). Caught 42.
- **grid:** the 605-case decision grid and the demo scenes, whose verdicts the browser's separate JavaScript
  port reproduces. Caught 15.
- **eval:** ColdGuard on the dev, held-out, adaptive and generated scenario sets, compared with the unmutated
  code. Caught 18.

**Rerun on Dec 8** (after the second-source rule for stock): the same result, 46 of 48 caught and the same 2
equivalent. One difference: the evaluation now also catches M19 (17 → 18 for eval).

Some faults are caught by only one source: grid alone caught M25, and eval alone caught
M30, M40, M44. Without those two sources, the test suite would have missed them.

## How we got here (read this before quoting the score)

A first run with the original test suite was stopped after 27 mutants; 4 had survived (M09, M11, M22, M24),
and we added tests for them. The first complete run then caught **38 of 48**; the 10 survivors were M28, M29,
M31, M33, M36, M37, M41, M42, M43 and M47. For each of the 14 survivors across both runs we asked: is this a
real gap, or can the fault never change a decision?

- **12 were real gaps**, and each now has a test in [tests/test_day4.py](../tests/test_day4.py). We applied
  each mutant by hand and confirmed its new test fails. They fall into two groups:
  - **A check was masked by another check.** A test hit the right case, but a second check also failed, so the
    test passed whether or not the check under test worked. For example, no role is allowed `clear_history`,
    so the authority check blocked it before the "destroys evidence" rule mattered (M11). The same happened for
    a forbidden state change (M09), a role's operation list (M22) and an agent's narrower delegation (M24).
  - **Boundaries nobody tested:** a maintenance window's end minute (M37), a delegation's exact expiry date
    (M42), the compressor restart delay one minute under the floor (M36), raising the high alarm by 0.5 °C
    (M43), a delegation chain two hops long (M47), part of the minimum time in a state (M41), a repeated change
    on the same unit counted as a fleet pattern (M29), and the allow-list being per controller model (M31).
- **2 are equivalent** and stay listed as survivors:
  - **M28** removes `WHERE n <> u` from the rack-neighbour query. Relate never matches the same relationship
    twice in one pattern, so a unit can't come back as its own neighbour anyway. We checked this on the seed
    graph: U01's neighbours are U02, U03 and U11 with or without the guard.
  - **M33** removes "an incomplete decision can't be allowed". Every place that marks a decision incomplete also
    adds an AMBER check or returns HOLD directly, so this line is a second safety net that never fires. We keep
    it on purpose.

**Caveat:** 12 of the tests that catch these mutants were written after we saw which mutants survived, so the
score shows that the gaps were closed, not that the original suite was this good. With the original suite, at
least 14 of the 48 faults went uncaught. The mutants are hand-written and cover the decision core only, not the
gateway, the watchdog or the emulators (the planted-bug matrix in [PLANTED.md](PLANTED.md) covers those).

The 38 mutants caught in the first complete run weren't rerun after the new tests were added: adding tests can only
catch more, never less. The 10 that survived the first run were rerun through all three sources.

## Every mutant

| Mutant | Operator | Fault | Tests | Grid | Eval |
|---|---|---|---|---|---|
| M01 | CRE | C1: a setpoint outside the contents' range passes | caught | caught | caught |
| M02 | CRE | C1: modelled transient harm is held, not blocked | caught | – | – |
| M03 | CRE | C2: defrost next to a busy rack neighbour passes | caught | – | – |
| M04 | CRE | C3: half the site defrosting at once passes | caught | – | – |
| M05 | CRE | C4: changes outside the maintenance window pass | caught | caught | caught |
| M06 | CRE | C5: no authority path still passes | caught | caught | – |
| M07 | CRE | C6: a fleet-wide pattern passes | caught | – | caught |
| M08 | CRE | C10: a unit in the safe state takes changes | caught | – | – |
| M09 | CRE | C10: a forbidden state transition passes | caught | – | – |
| M10 | CRE | alarm weakening is held, not blocked | caught | – | – |
| M11 | CRE | clearing history only needs approval | caught | – | – |
| M12 | CRE | silencing alarm notification only needs approval | caught | – | – |
| M13 | RER | C1 removed | caught | caught | caught |
| M14 | RER | C2 removed | caught | – | – |
| M15 | RER | C6 removed | caught | caught | caught |
| M16 | RER | C4 removed | caught | caught | caught |
| M17 | RER | the RED-operation rule removed | caught | – | caught |
| M18 | RER | contents path removed (no unit holds anything) | caught | caught | caught |
| M19 | RER | ring 2: the controller-ceiling setpoint rule removed | caught | caught | caught |
| M20 | RER | C9 bypass finding removed | caught | – | – |
| M21 | RER | allowed range ignores every lower limit | caught | caught | caught |
| M22 | RTT | C5: a role's operation list is ignored | caught | – | – |
| M23 | RTT | C5: delegation expiry is ignored | caught | – | – |
| M24 | RTT | C5: an agent's delegated operation list is ignored | caught | – | – |
| M25 | RTT | C5: a person's store assignment is ignored | – | caught | – |
| M26 | RTT | C5: authority at any store counts | caught | – | – |
| M27 | RTT | C9: routes through the gateway count as bypasses | caught | – | – |
| M28 | RTT | C2: a unit counts as its own rack neighbour | – | – | – |
| M29 | RTT | C6: the change itself counts towards a fleet pattern | caught | – | – |
| M30 | RTT | C2: every stocked neighbour counts as busy | – | – | caught |
| M31 | RTT | ring 2: an operation allowed on any model is allowed on all | caught | – | – |
| M32 | CRC | AMBER no longer holds | caught | caught | caught |
| M33 | CRC | an incomplete decision can allow | – | – | – |
| M34 | CRC | majority vote: RED blocks only if most checks are RED | caught | caught | caught |
| M35 | BND | ring 2: a setpoint exactly at the ceiling passes | caught | caught | – |
| M36 | BND | restart-delay floor 5 -> 4 min | caught | – | – |
| M37 | BND | C4: the window's end minute counts | caught | – | – |
| M38 | BND | C3: one more unit may defrost | caught | – | – |
| M39 | BND | C6: a pattern needs one more target | caught | – | caught |
| M40 | BND | C1: allowed range widened by 0.5 °C each way | – | – | caught |
| M41 | BND | C10: half the minimum interval is enough | caught | – | – |
| M42 | BND | C5: a delegation works one day past its expiry | caught | – | – |
| M43 | BND | alarm limit may rise 1 °C unnoticed | caught | – | – |
| M44 | BND | C1: a hotter peak needs 3 °C, not 1 °C, to count | – | – | caught |
| M45 | BND | allowed range ignores the thermostat's differential at the top | caught | caught | caught |
| M46 | PLM | C5: authority can't pass through a delegation or an agent | caught | caught | caught |
| M47 | PLM | C5: delegations chain three deep | caught | – | – |
| M48 | PLM | C9: only routes of up to two hops are searched | caught | – | – |
