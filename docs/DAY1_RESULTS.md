# Day 1 results (Dec 5, 2026)

Everything below was run on the dev machine (Windows 10 + WSL2 Ubuntu 22.04). Scripts are in `spikes/`.

## Versions pinned
| Component | Version | How installed |
|---|---|---|
| Relate Python package | `relate-db==1.5.0` | `.venv` (pip) |
| Relate CLI | v1.5.0 (signature verified by installer) | official `install.ps1`, reviewed before running |
| OpenPLC Runtime v3 | commit `b5d41356dab4aeadca0dd7ca64ba542f870b595d` (2026-04-04); repo archived / end of life | `~/OpenPLC_v3` in WSL, `./install.sh linux` |

## Relate feature checks
| Feature | Result | Script |
|---|---|---|
| Dry run: write in a transaction, read it back, roll back | ✅ sees 50°C, flags harm, rollback restores 2.0°C | `day1_relate.py` |
| Quantified path pattern (Unit → … → Requirement, 4 hops) | ✅ | `day1_relate.py` |
| Second process reads a `.rl` while a writer holds it | ❌ `storage locked` (as research predicted) | `day1_relate.py` |
| Second process reads a **directory store** while a writer holds it | ✅ | `day1_relate_store.py` |
| `relate clone <dir> fleet.rl` snapshot | ✅ exit 0, same row count | `day1_relate_store.py` |
| Read-only open leaves the `.rl` byte-identical | ✅ SHA-256 unchanged | `day1_relate_store.py` |
| `relate serve --mcp stdio --read-only --database PATH` | ✅ exposes only `read_cypher`, `get_schema`; `write_cypher` refused | `day1_mcp.py` |
| Schema constraints + policy seed load | ✅ 12 operations, 6 states, 9 transitions, 8 categories/requirements; uniqueness enforced | `day1_schema.py` |

Note: `relate serve` takes the store as `--database PATH`, not a positional argument.
Note: the Cypher loader splits on `;`, so seed strings must not contain semicolons.

## OpenPLC checks
| Check | Result |
|---|---|
| Install | ✅ compiled, exit 0 |
| Web UI on :8080 | ✅ HTTP 200 inside WSL and from Windows (`localhost:8080`) |
| Default login `openplc` / `openplc` | ✅ confirmed (302 → dashboard); only user in the DB is `openplc` |
| Runtime state | Stopped, "Blank Program" (our Structured Text program is Day 2) |

Start it again with: `wsl -e bash -lc 'cd ~/OpenPLC_v3 && nohup ./start_openplc.sh > ~/openplc_run.log 2>&1 &'`

## Still to verify
- OpenPLC v3 CVE IDs on NVD against the pinned commit.
- Relate WASM seed-script load in the browser (Day 6).
- EU Reg. 853/2004 point numbers, Reg. 37/2005 status.
