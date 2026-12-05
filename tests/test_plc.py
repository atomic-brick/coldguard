"""The OpenPLC tier. The register map check always runs; the rest needs a local OpenPLC running
plc/refrigeration.st (python tools/openplc_load.py) and is skipped otherwise."""

import re
import socket
from pathlib import Path

import pytest

from coldguard.protocols.registers import REGISTERS

ROOT = Path(__file__).resolve().parents[1]
ENDPOINT = "127.0.0.1:502"
ST_NAMES = {"setpoint": "setpoint_c", "diff": "diff_c", "defrost_interval": "defrost_interval_min",
            "defrost_max": "defrost_max_min", "defrost_term": "defrost_term_c", "alarm_high": "alarm_high_c",
            "alarm_delay": "alarm_delay_min", "alarm_enabled": "alarm_enabled", "restart_delay": "comp_min_off_min",
            "cmd_defrost": "cmd_start_defrost", "reported_air": "reported_air_c", "state": "state",
            "alarm_active": "alarm_active", "compressor": "compressor"}


def test_program_uses_coldguards_register_map():
    st = (ROOT / "plc" / "refrigeration.st").read_text(encoding="utf-8")
    located = {m.group(1): int(m.group(2)) for m in re.finditer(r"(\w+) AT %QW(\d+)", st)}
    by_name = {r.name: r.address for r in REGISTERS}
    for st_name, reg in ST_NAMES.items():
        assert located[st_name] == by_name[reg], st_name
    assert set(by_name) == set(ST_NAMES.values())


def _plc_running() -> bool:
    try:
        with socket.create_connection(("127.0.0.1", 502), timeout=0.5):
            pass
        from coldguard.protocols.modbus import ModbusClient
        m = ModbusClient("127.0.0.1", 502, timeout=1)
        try:
            import time
            probe = (m.read_holding(1, 112, 1)[0] + 1) & 0xFFFF   # a clock value the program hasn't seen yet
            m.write_single(1, 112, probe)
            deadline = time.monotonic() + 1.0                    # WSL's port forwarding adds latency
            while time.monotonic() < deadline:
                if m.read_holding(1, 105, 1)[0] == probe:        # the program echoes the plant clock
                    return True
                time.sleep(0.02)
            return False
        finally:
            m.close()
    except OSError:
        return False


needs_plc = pytest.mark.skipif(not _plc_running(), reason="no OpenPLC running plc/refrigeration.st on 127.0.0.1:502")


@needs_plc
def test_plc_behaves_like_the_emulated_controller():
    from coldguard import store
    from coldguard.sim.emulator import TICK_S, make_controller
    from coldguard.sim.plc import PLCController
    spec = next(u for s in store.devices().values() for u in s["units"] if u["unit_id"] == "U07")
    emu, plc = make_controller(spec), PLCController(spec, ENDPOINT)
    try:
        worst = starts_e = starts_p = 0
        last_e = last_p = False
        for _ in range(int(6 * 3600 / TICK_S)):
            emu.tick(TICK_S)
            plc.tick(TICK_S)
            starts_e += emu.compressor and not last_e
            starts_p += plc.compressor and not last_p
            last_e, last_p = emu.compressor, plc.compressor
            worst = max(worst, abs(emu.goods_c - plc.goods_c))
    finally:
        plc.close()
    assert abs(starts_e - starts_p) <= 1 and worst < 0.3


@needs_plc
def test_scene_openplc_blocks_allows_and_reverts_the_bypass():
    from coldguard import scenes
    r = scenes.openplc(out=lambda *_: None)
    assert r["verdicts"] == ["BLOCK", "ALLOW"] and r["watchdog"] == ["REVERT"] and r["plc_setpoint"] == 4.5
