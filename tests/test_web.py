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
