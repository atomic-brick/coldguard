# ColdGuard on every Relate release (SCOPE U5)

ColdGuard pins relate-db 1.5.0. To see whether that pin matters, and to give Relate a regression signal, we ran
the same code against all eight published releases, 1.0.0 to 1.5.0, each in its own virtualenv and its own
runtime folder:

    python tools/relate_versions.py ENVS_DIR --jobs 3

Raw results: [relate_versions.json](relate_versions.json). Windows 10, Python 3.13.1, Dec 6 2026, 3 releases
at a time.

## Results

| Relate | Graph (seed load) | Decisions same as 1.5.0 | Median / p95 decision | Tests | Evaluation same as sealed run | Precheck |
|---|---|---|---|---|---|---|
| 1.0.0 | 149 nodes, 241 rels (3.0 s) | 609/609 | 28.3 / 56.5 ms | 117/117 | all 4 sets | all features pass |
| 1.0.1 | 149, 241 (3.0 s) | 609/609 | 29.3 / 59.1 ms | 117/117 | all 4 sets | all features pass |
| 1.0.2 | 149, 241 (3.0 s) | 609/609 | 28.6 / 61.1 ms | 117/117 | all 4 sets | all features pass |
| 1.1.0 | 149, 241 (3.0 s) | 609/609 | 24.9 / 52.0 ms | 117/117 | all 4 sets | all features pass |
| 1.2.0 | 149, 241 (1.7 s) | 609/609 | 26.5 / 54.4 ms | 117/117 | all 4 sets | all features pass |
| 1.3.0 | 149, 241 (1.4 s) | 609/609 | 25.9 / 49.7 ms | 117/117 | all 4 sets | all features pass |
| 1.4.0 | 149, 241 (2.0 s) | 609/609 | 27.3 / 54.7 ms | 117/117 | all 4 sets | all features pass |
| 1.5.0 | 149, 241 (1.5 s) | 609/609 | 14.7 / 26.2 ms | 117/117 | all 4 sets | all pass |

- **Decisions:** the 605-case grid (every person × every unit × 11 setpoints, recorded on 1.5.0) plus four
  recorded demo scenes. The verdict, the outcome of every check, and the headline and time-to-harm of the scenes
  are identical on every release.
- **Evaluation:** dev, held-out, adaptive and generated sets; every system's summary matches the sealed run
  (`eval/results/results.json`). The soak was not rerun per release.
- **Precheck:** on releases before 1.5.0 the one FAIL is the version pin itself (`relate-db 1.0.0, pinned
  1.5.0`), which is what it's for. Every Relate feature check passes.
- **Tests:** the suite minus the OpenPLC and browser tests, which don't touch Relate's version. In the recorded
  run one test failed on all eight releases, 1.5.0 included: `test_demo_command_runs`. That was our bug, not
  Relate's. The demo printed the store path relative to the repo, which throws when the runtime folder lies
  elsewhere, as it does in this harness (`COLDGUARD_RUNTIME`). We fixed it (`cli._rel`) and reran
  `tests/test_graph.py` on all eight releases: 7/7 each. The JSON keeps the original "1 failed" lines.
- **Timing:** 1.5.0 and 1.4.0 ran last, two at a time instead of three, so their timings had less contention.
  1.5.0 still looks fastest, but the run was not built as a benchmark. Seed load got faster from 1.2.0 on.
- **Store format:** in an earlier quick pass, 1.0.0 opened a `.rl` store written by 1.5.0 and read it
  byte-identically.

## Issue #1137 on every release

[`tools/relate_1137_repro.py`](../tools/relate_1137_repro.py) is a standalone reproduction (needs only
`pip install relate-db`). One process opens a store for writing, and a second process opens it with
`read_only=True`.

| Store | 1.0.0 … 1.5.0 (all eight) |
|---|---|
| `.rl` file, writer open | refused: `OperationalError storage locked` |
| directory, writer open | opened, reads the data |

The same holds on every release, so it is long-standing, not a regression. ColdGuard works around it by keeping
live stores as directories and using `.rl` only for the committed graph (`data/fleet.rl`, written by `build-fleet`).

## Lessons for Relate

1. **Upgrades are safe for this workload.** Eight releases agree on 609 decisions, four evaluation sets and 117
   tests: Cypher semantics (paths, `OPTIONAL MATCH`, aggregation, parameters) did not move under us.
2. **#1137 deserves a fix or a documented contract.** A single `.rl` file is the natural thing to hand a
   dashboard or an MCP server, and today that reader is locked out while a writer has it open.
3. **A version-drift check is cheap.** `tools/relate_versions.py` is about 200 lines and needs no Relate
   internals. A project that pins Relate can run it before every upgrade, as our runbook (SCOPE §16) does.
