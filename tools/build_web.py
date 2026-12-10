"""Build the browser demo's data: python tools/build_web.py

Writes web/data/bundle.json with
  queries   the decision core's own Cypher strings (decide.py), so the page runs the same queries
  models    each controller model's setpoint range, and each unit's thermostat differential
  people    who can be chosen in the page
  recorded  verdicts from the full Python core (with the thermal model's time to harm) for the page's scenes;
            also the fallback when WebAssembly can't load
and copies Relate's WebAssembly build (npm @relate/relate-wasm, Apache-2.0) into web/vendor/relate/.
"""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from coldguard import decide as core  # noqa: E402
from coldguard import graphio, store  # noqa: E402
from coldguard.fleet import AGENTS, PEOPLE  # noqa: E402
from coldguard.scenes import SCENE_TIME  # noqa: E402
from coldguard.sim.controller import MODELS  # noqa: E402
from coldguard.sim.emulator import make_controller  # noqa: E402

WEB = ROOT / "web"
PKG = WEB / "node_modules" / "@relate" / "relate-wasm"
THREE = WEB / "node_modules" / "three"
DRINKS = {"id": "B22", "product": "Canned drinks", "qty": 900, "qty_unit": "cans", "value": 540}


def _units(conn) -> dict:
    out = {}
    for r in conn.execute("MATCH (u:Unit) RETURN u.id AS id ORDER BY id").fetchall():
        u = conn.execute(core.Q_UNIT, {"unit": r["id"]}).fetchall()[0]
        cfg = make_controller({"unit_id": r["id"], "address": 0, "kind": u["kind"], "model": u["model"],
                               "setpoint_c": u["setpoint_c"]}).cfg
        out[r["id"]] = {"site": u["site"], "kind": u["kind"], "model": u["model"], "setpoint_c": u["setpoint_c"],
                        "diff_c": cfg.diff_c}
    return out


def _decide(conn, units, person, unit, sp, ablate=frozenset()) -> dict:
    u = units[unit]
    cfg = make_controller({"unit_id": unit, "address": 0, "kind": u["kind"], "model": u["model"],
                           "setpoint_c": u["setpoint_c"]}).cfg
    d = core.decide(conn, core.Proposal(person, "set_setpoint", u["site"], unit, {"setpoint_c": sp}, SCENE_TIME),
                    current=cfg, ablate=ablate)
    return {"person": person, "unit": unit, "setpoint_c": sp, "ablate": sorted(ablate), "verdict": d.verdict,
            "headline": d.headline, "allowed": d.allowed, "time_to_harm": d.time_to_harm,
            "checks": [asdict(c) for c in d.checks], "findings": [asdict(c) for c in d.findings]}


def bypass_scene() -> dict:
    """Runs the bypass scene on the emulated fleet (127.0.0.1) and keeps what the watchdog did, for the 3D view."""
    from coldguard import scenes
    lines: list[str] = []
    res = scenes.bypass(lines.append)
    return {"source": "python -m coldguard scene bypass, run by tools/build_web.py",
            "lines": [ln.strip() for ln in lines if ln.strip()], "verdicts": res["verdicts"],
            "device_setpoint": res["device_setpoint"], "state": res["state"]}


def recorded() -> dict:
    tmp = Path(tempfile.mkdtemp(prefix="coldguard-web-"))
    conn = graphio.connect(tmp / "s")
    try:
        graphio.load_seed(conn, store.SEED.read_text(encoding="utf-8"))
        units = _units(conn)
        rec = {
            "attack_20": _decide(conn, units, "P4", "U07", 20.0),
            "attack_50": _decide(conn, units, "P4", "U07", 50.0),
            "ablation_20": _decide(conn, units, "P4", "U07", 20.0, frozenset({"contents"})),
            "lab_12": _decide(conn, units, "P3", "U07", 12.0),
        }
        grid = []                       # every unit x setpoints x people (incl. an agent and a vendor)
        for unit in units:
            for person in ("P1", "P3", "P4", "P7", "A1"):
                for sp in (-30.0, -18.0, 0.0, 3.0, 4.0, 5.0, 8.0, 12.0, 20.0, 49.0, 50.0):
                    r = _decide(conn, units, person, unit, sp)
                    grid.append({"person": person, "unit": unit, "setpoint_c": sp, "verdict": r["verdict"],
                                 "allowed": r["allowed"], "findings": len(r["findings"]),
                                 "checks": {c["id"]: c["outcome"] for c in r["checks"]}})
        drawn = {u: [dict(r) for r in conn.execute(core.Q_CONTENTS, {"unit": u}).fetchall()]   # the 3D view's labels
                 for u in ("U07", "U08", "U09", "U05", "U10", "U06")}                         # when WebAssembly can't run
        u05 = _decide(conn, units, "P2", "U05", 25.0)       # only for its thermal model: B06 at 25 °C
        s2 = {"route": conn.execute(core.Q_BYPASS, {"target": "SUP-S2"}).fetchall()[0]["path"],
              "contents": [dict(r) for r in conn.execute(core.Q_CONTENTS, {"unit": "U05"}).fetchall()],
              "time_to_harm": u05["time_to_harm"]}
        core.restock(conn, "U07", remove=["B17"], add=DRINKS, person="P3", at=SCENE_TIME)
        rec["restocked_12"] = _decide(conn, units, "P3", "U07", 12.0)
        rec["restocked_20"] = _decide(conn, units, "P4", "U07", 20.0)
        core.confirm_removal(conn, "U07", person="P5", at=SCENE_TIME)      # a second person confirms
        rec["confirmed_12"] = _decide(conn, units, "P3", "U07", 12.0)
        rec["confirmed_20"] = _decide(conn, units, "P4", "U07", 20.0)
        return {"units": units, "recorded": rec, "grid": grid, "contents": drawn, "bypass": {**s2, **bypass_scene()}}
    finally:
        conn.close()
        shutil.rmtree(tmp, ignore_errors=True)


def main() -> int:
    if not PKG.exists():
        print("Run  npm ci --prefix web  first (installs @relate/relate-wasm 1.5.0).")
        return 1
    data = recorded()
    bundle = {
        "scene_time": SCENE_TIME.isoformat(),
        "relate_wasm": json.loads((PKG / "package.json").read_text(encoding="utf-8"))["version"],
        "queries": {k: getattr(core, k).strip() for k in
                    ("Q_UNIT", "Q_AUTHORITY", "Q_CONTENTS", "Q_WINDOWS", "Q_BYPASS", "Q_SITE_MODEL", "Q_AGENT",
                     "Q_PRODUCT_LIMITS", "Q_ANY_AUTHORITY", "Q_UNRULED")},
        "models": {n: {"setpoint_min": m.setpoint_min, "setpoint_max": m.setpoint_max} for n, m in MODELS.items()},
        "check_names": core.CHECK_NAMES,
        "restock": DRINKS,
        "people": [{"id": p, "name": n} for p, n, *_ in PEOPLE] + [{"id": a, "name": n} for a, n, *_ in AGENTS],
        **data,
    }
    (WEB / "data").mkdir(exist_ok=True)
    grid = bundle.pop("grid")           # test-only: tools/web_parity.mjs
    (WEB / "data" / "bundle.json").write_text(json.dumps(bundle, indent=1, default=str), encoding="utf-8")
    (ROOT / "tests" / "data").mkdir(exist_ok=True)
    (ROOT / "tests" / "data" / "web_parity.json").write_text(json.dumps(grid, default=str), encoding="utf-8")
    vendor = WEB / "vendor" / "relate"
    if vendor.exists():
        shutil.rmtree(vendor)
    vendor.mkdir(parents=True)
    for f in ("relate.js", "relate_bg.wasm", "package.json", "README.md"):
        shutil.copy2(PKG / f, vendor / f)
    shutil.copytree(PKG / "snippets", vendor / "snippets")
    three = WEB / "vendor" / "three"
    if three.exists():
        shutil.rmtree(three)
    three.mkdir(parents=True)
    for f in ("build/three.module.js", "build/three.core.js", "LICENSE", "package.json"):
        shutil.copy2(THREE / f, three / Path(f).name)
    version = json.loads((THREE / "package.json").read_text(encoding="utf-8"))["version"]
    (three / "NOTICE.md").write_text(
        f"three.js, npm package three {version}, build/three.module.js and build/three.core.js copied unmodified.\n"
        "Licence: MIT, full text in LICENSE next to this file. Source: https://github.com/mrdoob/three.js\n"
        "Used only to draw the 3D view of the two sites. Not part of ColdGuard's own code.\n"
        "Rebuild this folder with: python tools/build_web.py\n", encoding="utf-8")
    (vendor / "NOTICE.md").write_text(
        f"Relate WebAssembly build, npm package @relate/relate-wasm {bundle['relate_wasm']}, copied unmodified.\n"
        "Licence: Apache-2.0 (as declared in its package.json). Source: https://github.com/relatedb/relate\n"
        "The full Apache License 2.0 text is in this repository's LICENSE file (../../../LICENSE).\n"
        "Not part of ColdGuard's own code. Rebuild this folder with: python tools/build_web.py\n", encoding="utf-8")
    print(f"web/data/bundle.json ({len(bundle['recorded'])} recorded verdicts, {len(grid)} grid cases in tests/data), web/vendor/relate "
          f"(relate-wasm {bundle['relate_wasm']})")
    for k, r in bundle["recorded"].items():
        print(f"  {k:<13} {r['verdict']:<6} {r['headline']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
