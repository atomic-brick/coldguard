# OpenPLC tier

> **Optional.** OpenPLC v3 "has reached End of Life and is no longer maintained" (its README; the successor is
> OpenPLC Runtime v4). We pin the last commit we tested. Nothing else in ColdGuard needs it, and the expected output
> is recorded in [docs/recordings/openplc.txt](../docs/recordings/openplc.txt).

Unit U07 (the blood fridge) can run on a real, unmodified **OpenPLC Runtime v3** instead of an emulated
controller. The PLC runs `refrigeration.st`, our IEC 61131-3 Structured Text program: thermostat with
differential, defrost cycle (interval, max time, termination temperature, drip), high-temperature alarm with
delay and post-defrost hold-off, and a minimum compressor restart delay. Its parameters sit on the same Modbus
holding registers as the emulated controllers (`coldguard/protocols/registers.py`), so the gateway, the
watchdog and every check work unchanged.

**Hardware-in-the-loop.** There is no real fridge: ColdGuard's thermal model plays it
(`coldguard/sim/plc.py`). Each 10-second step the plant writes the air and evaporator temperatures and its clock
to the PLC, waits until the program has scanned them (it echoes the clock), reads the compressor and heater
outputs, and steps the physics. The program runs on that clock, so a demo can run faster than real time.

**Same behaviour as the emulated controller** (`python tools/plc_parity.py`, same plant, same start):

| Run | Compressor starts | Defrosts | Largest goods-temperature difference |
|---|---|---|---|
| U07 blood fridge, 12 h at 4 °C | 60 / 60 | 1 / 1 | 0.08 °C |
| U07, 6 h after an attack sets 20 °C | 0 / 0 | 0 / 0 | 0.00 °C |
| U09 plasma freezer, 12 h at −30 °C | 46 / 46 | 2 / 2 | 0.78 °C |

## Run it (tested: WSL2 Ubuntu on Windows 10)

1. Install OpenPLC v3 at the pinned commit in WSL:
   `git clone https://github.com/thiagoralves/OpenPLC_v3 && cd OpenPLC_v3 && git checkout b5d41356dab4aeadca0dd7ca64ba542f870b595d && ./install.sh linux`
2. Start it: `./start_openplc.sh` (web UI on :8080, Modbus on :502, both reachable from Windows as localhost).
3. `python tools/openplc_load.py` logs in to the local runtime, uploads `refrigeration.st`, compiles it with
   OpenPLC's own compiler and starts it.
4. `python -m coldguard scene openplc`

Or with Docker: `plc/docker-compose.yml` (written from OpenPLC's own Dockerfile; not yet run here).

## What the scene shows (real output)

```
Stolen contractor login, U07 -> 20°C through the gateway: HTTP 403 BLOCK  C1 Contents limit: setpoint 20°C is
    outside 3..5°C allowed for Red cell concentrate in U07 today; harm in 95 min
    setpoint in the PLC: 4°C
Lab manager P3, U07 -> 4.5°C: HTTP 200 ALLOW; setpoint in the PLC: 4.5°C
Attacker skips the gateway and writes 20°C straight to the PLC's own Modbus port (127.0.0.1:502):
    setpoint in the PLC: 20°C
    watchdog REVERT   U07: setpoint_c 4.5->20 changed on the controller without passing the gateway; reverted
       C1 path: U07 -> B17 -> Red cell concentrate -> blood_red_cells -> edqm_rbc
       had it stayed: B17 Red cell concentrate harmed after 87 min
Setpoint in the PLC after the watchdog's poll: 4.5°C
```

## Safety

Everything runs on this machine against our own runtime. `tools/openplc_load.py` refuses any host that is not
localhost. The PLC's factory login and open Modbus port are the weakness class of the real incidents; here they
stay on 127.0.0.1. Never point these tools at a real PLC.
