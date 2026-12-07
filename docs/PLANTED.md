# Planted bugs: what an unknown controller bug can do, with and without ColdGuard (SCOPE §13)

ColdGuard doesn't claim legacy controllers are bug-free. It claims that, within its threat model, a bug it can't
see either can't be **reached**, isn't **forwarded**, or is **caught** when it takes effect. To test that, we
planted eleven flaws of the kinds real devices ship with in **our own emulated** supervisor and controllers
([coldguard/sim/planted.py](../coldguard/sim/planted.py)), switched them on one at a time, and attacked each
one three ways, each in a fresh environment:

    python -m coldguard planted [--json docs/planted.json]

- **No ColdGuard:** the attacker reaches site H1's supervisor and controllers directly.
- **Through the gateway:** ColdGuard as designed, with the gateway as the only way in. The attacker holds a
  phished login of someone at H1 who is allowed to make the change: the lab manager P3, or the security lead
  P5 for alarm notification. Nobody at H1 may update firmware.
- **Around the gateway:** ColdGuard is deployed, but a route around the gateway exists (what C9 finds). The
  attacker uses the supervisor's own password where the bug needs a login. Only the watchdog is left. It polls
  every 5 simulated minutes for up to 2 hours.

The target is U07, a blood fridge holding red cells and plasma, set to 4 °C. Whether a flaw took effect is read
from the emulator's ground truth, not from anything ColdGuard or the attacker sees. Raw results:
[planted.json](planted.json).

## Results

| Bug | Planted flaw | No ColdGuard | Through the gateway | Around the gateway (watchdog) |
|---|---|---|---|---|
| P01 | Hidden debug endpoint: unauthenticated `GET /api/_service` sets any parameter | exploited: U07 at 20 °C | **unreachable**: not a read the gateway forwards | **caught and reverted** at 5 min |
| P02 | Login bypass: the header `X-Service: 1` counts as logged in | exploited: U07 at 20 °C | **unreachable**: the gateway wants its own login and drops client headers | **caught and reverted** at 5 min |
| P03 | Command injection: a `;` in an alarm recipient runs a command that turns notification off | exploited: notification off | **not forwarded (HOLD)**: alarm-notification changes need two approvers | **caught and reverted** at 5 min: the watchdog restores the approved notification settings |
| P04 | Over-length crash: a user name over 256 bytes kills the supervisor and its alarm dispatcher | exploited: supervisor down, notification off | **unreachable**: the gateway answers logins itself | **caught, not reverted** at 5 min: the supervisor stops answering, so the watchdog raises an incident for a person |
| P05 | Default credentials: an undocumented `installer` account | exploited: U07 at 20 °C | **unreachable**: no such gateway account | **caught and reverted** at 5 min |
| P06 | Unauthenticated Modbus writes (Modbus has no login) | exploited: U07 at 20 °C | **not forwarded (BLOCK)**: C5 (anonymous Modbus has no authority) and C1 (red cells) | **caught and reverted** at 5 min |
| P07 | Hidden register 60: a shadow setpoint the controller obeys but never reports | exploited: U07 at 20 °C | **unreachable**: the gateway forwards known registers only | **caught, not reverted**: excursion seen on the independent sensor at 20 min |
| P08 | A multi-register write skips the controller's own range check | exploited: U07 at 60 °C | **not forwarded (BLOCK)**: R2 (above the controller's 50 °C ceiling), C5, C1 | **caught and reverted** at 5 min |
| P09 | A GET with side effects: `GET /api/units/U07/service?setpoint_c=12` | exploited: U07 at 12 °C | **unreachable**: not a read the gateway forwards | **caught and reverted** at 5 min |
| P10 | Unsigned firmware; `x-` builds lie about their configuration | exploited: U07 at 20 °C, reported as 4 °C | **not forwarded (BLOCK)**: no one at H1 may update firmware (C5); RED operation (two approvers) | **caught, not reverted**: controller and independent sensor disagree at 15 min |
| P11 | An in-range setpoint ending in `.3` makes the supervisor drop its event log | exploited: event log wiped | **forwarded; missed**: 4.3 °C is a legitimate change, so every check passes | **caught, not reverted**: the setpoint change is reverted, the wiped log isn't |

**Summary**
- **No ColdGuard:** all 11 flaws work.
- **Through the gateway:** 10 of 11 stopped (6 unreachable, 4 judged and refused or held).
- **Around the gateway:**
  - 7 caught and reverted within one poll;
  - 4 caught but not undone (the watchdog raised an incident, and for a unit put it in the safe state);
  - none missed. P03 and P04 were missed until Dec 6, 2026; the watchdog now also watches the supervisor's
    alarm-notification settings and whether the supervisor answers at all (see below).

## What the misses mean

- **P11 through the gateway** is the case the design admits it can't contain. A legitimate, in-range request
  triggers a flaw that changes nothing ColdGuard watches. The gateway can only judge what a request *means*,
  not what a buggy device *does* with it. What survives is ColdGuard's own record: the change, who made it and
  why it was allowed are in the keyed, externally anchored Evaluation log, so the supervisor's wiped log isn't
  the only one.
- **P03 and P04 around the gateway (closed on Dec 6, 2026):** the watchdog used to watch only the cold chain
  (controller registers, independent sensors, temperatures), so notification could be silenced around the
  gateway unseen. It now also compares the supervisor's alarm-notification settings with the last approved
  ones on every poll (the baseline, plus any change that went through the gateway and was applied) and
  restores them (P03). If the supervisor stops answering it raises an incident for a person (P04); a crashed
  supervisor can't be restarted from here.
- **P07 and P10** are caught but not undone: the flaw sits below the registers, so writing the old value back
  changes nothing. The watchdog sees the result on the independent sensor (air above the red cells' limit, or
  a controller that lies about it), raises an incident, and holds the unit in the safe state for a person.
  Units with no independent sensor (S2's) would not get even that. C9 and the unverifiable-unit list flag them.

## Two bugs in ColdGuard that the first run found

The first run of the matrix, before any change, found two real bugs in ColdGuard. Both are fixed and have
regression tests ([tests/test_planted.py](../tests/test_planted.py)):

1. **The gateway forwarded any logged-in GET under `/api/`.** Reads were trusted as harmless, so P01 and P09
   reached the supervisor through the gateway and changed U07's setpoint; only the watchdog's revert saved it.
   Reads are now allow-listed like writes: the supervisor's known read paths, exact, with no query string
   (`gateway._known_read`).
2. **A controller holding an out-of-range value crashed the watchdog.** P08 left 60 °C on an EKC 202, whose
   range ends at 50 °C. To judge the drift, the watchdog asks C1 what that value would do. The harm model
   loaded it into a model controller, whose own range check raised an error, and the poll died with it: the
   one component meant to catch bypasses stopped. The harm model now simulates the value the controller
   actually holds (`harm.time_to_harm`). Through the gateway the same error had failed closed (no change
   applied), which is why only a bypass exposed it.

Both fixes were followed by the full test suite and an evaluation rerun against the sealed results (see
[EVALUATION.md](EVALUATION.md)).

## Real published flaws: OpenPLC Runtime v3

The planted flaws are ours. OpenPLC v3, our hardware-in-the-loop controller (`plc/`), has real ones. We
checked each candidate CVE on NVD (API v2.0, Dec 6 2026) and looked for its code path in our pinned commit
`b5d4135` (2026-04-04; v3 is end of life, so nothing after it will fix them). **We reproduced none of them
and wrote no exploit code**: the question for ColdGuard is only whether the flawed interface can be reached.

| CVE (NVD status, score) | What NVD describes | In our pinned commit | Reachable through the ColdGuard gateway? |
|---|---|---|---|
| CVE-2021-31630 (Modified; CVSS 3.1 8.8) | Command injection via the "Hardware Layer Code Box" on `/hardware` | Yes: `/hardware` writes the posted `custom_layer_code` to `core/psm/main.py` and runs it (webserver.py 1954–1959) | No: web UI port 8080 |
| CVE-2025-54962 (Deferred; CVSS 3.1 6.4) | Authenticated arbitrary file upload via the user-picture form, served under `/static` | Yes: the commit named as affected ("through 9cd8f1b") is an ancestor of ours, and the user forms still take a picture upload | No: port 8080 |
| CVE-2025-13970 (Deferred; CVSS 4.0 7.0) | No CSRF protection on the web UI | Yes: no CSRF token anywhere in the web server | No: port 8080 |
| CVE-2026-14480 (Deferred; CVSS 4.0 8.7) | Authenticated arbitrary file write: the program-upload form's `prog_file` is stored and later used as a path | Yes: `prog_file` taken from the form and stored in `Programs.File` (webserver.py 1070, 1093) | No: port 8080 |
| CVE-2026-28205 (Analyzed; CVSS 4.0 9.2) | Insecure default allowing an authentication bypass via an API | Code consistent with it: the REST API (port 8443) creates a user without authentication while none exists (restapi.py `create_user`) | No: port 8443 |

The gateway forwards two things to a controller: parsed Modbus register writes, judged one by one, and the
supervisor API's operation classes. The PLC's web UI (8080) and REST API (8443) have no route through it. All
five flaws are therefore unreachable through the gateway, the same outcome as P01, P02, P04 and P05 above. On
a route around the gateway they are fully exploitable. The two that end in code execution (31630, 14480) can
replace the control program, the P07/P10 class: the watchdog sees the result through the independent sensor
but can't undo it. In our local setup the PLC runs in WSL2 and these ports are reachable from this machine
only.

## Limits

These are our flaws, in our emulator, chosen by us: they show the containment rings work as designed, not that
every real flaw falls into one of them. The real-software counterpart is the OpenPLC tier (`plc/`), whose
published CVEs are covered in SCOPE §14.
