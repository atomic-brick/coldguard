"""The browser demo: its decision code on relate-wasm gives the Python core's verdicts, and its data is current."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"


@pytest.mark.skipif(shutil.which("node") is None or not (WEB / "vendor" / "relate" / "relate_bg.wasm").exists(),
                    reason="needs Node and web/vendor/relate (python tools/build_web.py)")
def test_browser_decisions_match_the_python_core():
    r = subprocess.run(["node", str(ROOT / "tools" / "web_parity.mjs")], capture_output=True, text=True,
                       encoding="utf-8", timeout=300)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "grid: 605/605 cases the same" in r.stdout


def test_bundle_queries_are_the_cores_queries():
    from coldguard import decide as core
    b = json.loads((WEB / "data" / "bundle.json").read_text(encoding="utf-8"))
    for name, q in b["queries"].items():
        assert q == getattr(core, name).strip(), f"{name} changed: rerun python tools/build_web.py"
    assert b["check_names"] == core.CHECK_NAMES


def test_page_never_writes_outside_restock():
    app = (WEB / "app.js").read_text(encoding="utf-8")
    assert "WRITE.test(q)" in app                     # the query box refuses writes
    assert "fetch(" in app and "http" not in app.replace("https://", "")    # loads only its own files


def test_bundle_has_the_recorded_bypass_for_the_3d_view():
    b = json.loads((WEB / "data" / "bundle.json").read_text(encoding="utf-8"))["bypass"]
    assert b["route"] == ["Internet", "Modem4G-S2", "LAN-S2", "SUP-S2"]
    assert b["verdicts"] == ["REVERT", "REVERT", "ESCALATE"]
    assert b["time_to_harm"][0]["harm_min"] == 256.0
    assert any("harmed after 256 min" in line for line in b["lines"])     # thermal model agrees with the watchdog


def test_recorded_labels_match_the_graph():
    """The 3D labels' fallback (no WebAssembly) must say what the committed graph says each unit holds."""
    from coldguard import decide as core, graphio, store
    b = json.loads((WEB / "data" / "bundle.json").read_text(encoding="utf-8"))["contents"]
    assert sorted(b) == ["U05", "U06", "U07", "U08", "U09", "U10"]
    conn = graphio.connect(ROOT / "data" / "fleet.rl", read_only=True)
    try:
        for unit, rows in b.items():
            live = [dict(r) for r in conn.execute(core.Q_CONTENTS, {"unit": unit}).fetchall()]
            assert [(r["batch"], r["qty"]) for r in rows] == [(r["batch"], r["qty"]) for r in live], unit
    finally:
        conn.close()
    assert b["U07"][0]["qty"] == 42 and b["U10"][0]["qty"] == 900


def test_three_js_is_vendored_with_its_licence():
    three = WEB / "vendor" / "three"
    assert (three / "LICENSE").read_text(encoding="utf-8").startswith("The MIT License")
    assert json.loads((three / "package.json").read_text(encoding="utf-8"))["version"] == "0.187.0"
    for f in ("three.module.js", "three.core.js", "NOTICE.md"):
        assert (three / f).exists()
