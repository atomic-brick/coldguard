# Day 2 results (Dec 5, 2026)

**Tripwire met:** a copy of the repo with only the files git tracks, a brand-new venv and `pip install -e .`
(installs only `relate-db 1.5.0`), then `python -m coldguard demo`. Install took 32 s, the demo 6 s.
`python -m coldguard precheck`: all required checks pass. Windows 10, Python 3.13.1. Other OSes and Python versions are covered by Day 7 CI.

## What exists now
| Piece | File | Notes |
|---|---|---|
| Thermal model | `coldguard/sim/thermal.py` | Larsen 2007 benchmark + ambient-coupled load + defrost heater (Day 1 notes) |
| Case controller | `coldguard/sim/controller.py` | EKC 202 / XR60CX-style: thermostat, defrost cycle, alarm, anti-short-cycle, the model's own ceilings |
| Modbus/TCP (own) | `coldguard/protocols/modbus.py` | FC 3/6/16, strict parser, clean re-framing. Interop-tested against pymodbus 3.16.3 |
| Register map | `coldguard/protocols/registers.py` | Each writable register → its ColdGuard operation class |
| Store emulator | `coldguard/sim/emulator.py` | Per site: Modbus server, supervisor JSON API (one endpoint per operation class), independent sensor endpoint, sim clock |
| Fleet | `coldguard/fleet.py` | 3 sites, 11 units, 134 nodes / 196 relationships |
| Artefacts | `data/fleet.rl`, `web/fleet_seed.cypher`, `data/devices.json` | Deterministic rebuild: `python -m coldguard build-fleet` |
| CLI | `coldguard/cli.py` | `demo [--serve] [--speed N]`, `build-fleet`, `precheck` |

## Supervisor API (emulated, deliberately as permissive as the real products)
`POST /api/login` · `GET /api/info` (public banner) · `GET /api/units[/<id>]` · `POST /api/units/<id>/params`
(set_setpoint, set_defrost_*, set_alarm_limits) · `POST /api/units/<id>/defrost` · `POST /api/notify` · `POST /api/users`
· `POST /api/config/restore` · `POST /api/firmware` · `POST /api/history/clear` · `POST /api/debug/modbus` ·
`GET /api/history` · `GET /api/events`. Sensors: `GET /sensors` on a separate port.

S1 keeps default `admin`/`admin` (XWEB-style), as in the attack reports. S2 and H1 do not.

## Tests: 35 passing (`python -m pytest`)
Thermal (8), Modbus framing and pymodbus interop (9), emulator over HTTP and Modbus (11), graph artefacts and demo (7). Thread exceptions are treated as errors.

## Bugs found and fixed today
- **U11 and U04 shared Modbus address 4 at S1**, so one controller would have shadowed the other. U11 is now on address 5. A test checks addresses are unique per site, and the emulator refuses duplicates.
- **`with Fleet(...).start()` started every server twice**, leaving stray threads selecting on closed sockets. `start()` is now idempotent, and `stop()` joins each serve thread before closing its socket.
- **`°`, `–` and `§` printed as `�`** when output is piped (CI logs, Git Bash). The CLI now writes UTF-8 whenever stdout isn't an interactive console.

## Differences from the plan
- `data/fleet.rl` is written directly by `build-fleet`, not through `relate clone` of the runtime store. The Python package has no clone API, and judges shouldn't need the CLI. `precheck` and a test prove that `fleet.rl` and `fleet_seed.cypher` hold the same graph (counts and labels). `relate clone` stays as the snapshot path for the live store (`graphio.snapshot`).
- Python ≥ 3.9 is declared but only 3.13 has been run so far.
