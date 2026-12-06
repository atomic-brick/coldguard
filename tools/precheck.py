"""The submission checklist (SCOPE §10), checked by a script on Dec 10 and Dec 11.

    python tools/precheck.py [--offline]

Each line is PASS, FAIL or TODO. TODO marks something only a person can finish, such as recording the video or
making the repository public. Online checks: the repository's visibility, topics and licence on GitHub (needs
the `gh` CLI, logged in), and Relate version drift: whether a newer relate-db (PyPI) or @relate/relate-wasm
(npm) than the pinned one has come out since we tested. A newer release isn't a failure; it means rerunning
tools/relate_versions.py on it before submitting. Exit code 1 if anything FAILs.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = "atomic-brick/coldguard"
TOPICS = ("relate", "relate-neo4j-hackathon")
README_NEEDS = {                      # Devpost's README items -> words the section must contain
    "use case": r"use case|problem",
    "how it uses Relate": r"relate",
    "setup and run": r"pip install|python -m coldguard",
    "where the data lives": r"data/fleet\.rl",
    "store mode (directory + .rl, #1137)": r"directory store|#1137|1137",
    "AI tools used": r"\bAI\b|Claude",
    "honest limits": r"limit",
    "demo video link": r"youtu\.?be|vimeo\.com|loom\.com",
}
TEMPLATE_HEADINGS = ["## Use case", "## How it uses Relate", "## Setup and run", "## Where the data lives"]
TEMPLATE_BULLETS = [r"- \*\*Mode: (in memory|directory|single file)", r"- \*\*Why this mode:", r"- \*\*What the graph models"]
results: list[tuple[str, str, str]] = []


def check(status: str, name: str, detail: str = "") -> None:
    results.append((status, name, detail))


def _git(*args) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True).stdout


def local() -> None:
    tracked = set(_git("ls-files").splitlines())
    readme = ROOT / "README.md"
    if not readme.exists():
        check("FAIL", "README.md", "missing")
    else:
        text = readme.read_text(encoding="utf-8")
        lines = text.splitlines()
        at = [lines.index(h) if h in lines else -1 for h in TEMPLATE_HEADINGS]
        ok = -1 not in at and at == sorted(at) and all(re.search(b, text) for b in TEMPLATE_BULLETS)
        check("PASS" if ok else "FAIL", "README follows Devpost's template",
              "headings in order, Mode / Why this mode / What the graph models" if ok else
              f"needs headings {TEMPLATE_HEADINGS} in that order and the three Relate bullets")
        missing = [k for k, rx in README_NEEDS.items() if not re.search(rx, text, re.I)]
        check("FAIL" if missing else "PASS", "README covers Devpost's items",
              ("missing: " + ", ".join(missing)) if missing else "")
    check("PASS" if "data/fleet.rl" in tracked else "FAIL", "persistent store committed", "data/fleet.rl")
    try:
        sys.path.insert(0, str(ROOT))
        from coldguard import graphio
        c = graphio.connect(ROOT / "data" / "fleet.rl", read_only=True)
        n = c.execute("MATCH (n) RETURN count(n) AS n").fetchall()[0]["n"]
        c.close()
        check("PASS" if n else "FAIL", "data/fleet.rl opens read-only", f"{n} nodes")
    except Exception as e:                                       # noqa: BLE001
        check("FAIL", "data/fleet.rl opens read-only", f"{type(e).__name__}: {e}")
    uses = [p for p in (ROOT / "coldguard").glob("*.py") if re.search(r"^import relate|^\s*import relate\b",
                                                                       p.read_text(encoding="utf-8"), re.M)]
    check("PASS" if uses else "FAIL", "Relate actually used in the code", ", ".join(p.name for p in uses))
    check("PASS" if (ROOT / "LICENSE").exists() and "LICENSE" in tracked else "FAIL", "open-source licence file",
          "LICENSE (Apache-2.0)")
    keys = re.compile(r"(sk-ant-[A-Za-z0-9_-]{10,}|sk-[A-Za-z0-9]{32,}|AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{30,})")
    leaked = [f for f in tracked if (ROOT / f).is_file() and (ROOT / f).stat().st_size < 2_000_000
              and keys.search((ROOT / f).read_text(encoding="utf-8", errors="ignore"))]
    check("FAIL" if leaked else "PASS", "no API keys in the repository", ", ".join(leaked[:5]))
    llm = [f for f in tracked if f.startswith("coldguard/") and f.endswith(".py") and
           re.search(r"^\s*(import|from) (anthropic|openai)\b", (ROOT / f).read_text(encoding="utf-8"), re.M)]
    check("FAIL" if llm else "PASS", "no LLM or API key needed at runtime", ", ".join(llm))
    dirty = [l for l in _git("status", "--porcelain").splitlines() if not l.endswith(".claude/")]
    check("FAIL" if dirty else "PASS", "working tree committed", f"{len(dirty)} changed file(s)" if dirty else "")
    ahead = _git("rev-list", "--count", "@{u}..HEAD").strip()
    check("PASS" if ahead == "0" else "FAIL", "everything pushed", f"{ahead or '?'} commit(s) not pushed" if ahead != "0" else "")
    check("TODO", "demo video (1-2 min, viewable without login)", "recorded and linked in the README by a person")


def online() -> None:
    if shutil.which("gh") is None:
        check("TODO", "GitHub repository settings", "gh CLI not installed: check visibility and topics by hand")
    else:
        p = subprocess.run(["gh", "repo", "view", REPO, "--json", "visibility,repositoryTopics,licenseInfo"],
                           capture_output=True, text=True)
        if p.returncode:
            check("FAIL", "GitHub repository readable", p.stderr.strip()[:120])
        else:
            info = json.loads(p.stdout)
            public = info["visibility"] == "PUBLIC"
            check("PASS" if public else "TODO", "repository public",
                  "" if public else f"is {info['visibility'].lower()}: make it public at submission")
            topics = {t["name"] for t in (info.get("repositoryTopics") or [])}
            missing = [t for t in TOPICS if t not in topics]
            check("PASS" if not missing else ("FAIL" if public else "TODO"), "repository topics",
                  ("add: " + ", ".join(missing)) if missing else ", ".join(TOPICS))
            lic = (info.get("licenseInfo") or {}).get("key")
            check("PASS" if lic else "TODO", "GitHub detects the licence", lic or "shows after LICENSE is pushed")
    drift()


def _json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "coldguard-precheck", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read())


def drift() -> None:
    """Relate version drift: the pins we tested against vs the latest published releases."""
    pinned_py = re.search(r'"relate-db==([^"]+)"', (ROOT / "pyproject.toml").read_text(encoding="utf-8")).group(1)
    pinned_js = json.loads((ROOT / "web" / "package.json").read_text(encoding="utf-8"))["dependencies"]["@relate/relate-wasm"]
    tested = {r["version"] for r in json.loads((ROOT / "docs" / "relate_versions.json").read_text(encoding="utf-8"))}
    for name, pinned, url, key in (("relate-db (PyPI)", pinned_py, "https://pypi.org/pypi/relate-db/json", "py"),
                                   ("@relate/relate-wasm (npm)", pinned_js,
                                    "https://registry.npmjs.org/@relate%2Frelate-wasm/latest", "js")):
        try:
            data = _json(url)
            latest = data["info"]["version"] if key == "py" else data["version"]
        except Exception as e:                                    # noqa: BLE001
            check("TODO", f"Relate drift: {name}", f"couldn't reach the registry ({type(e).__name__})")
            continue
        if latest == pinned:
            check("PASS", f"Relate drift: {name}", f"pinned {pinned} is the latest")
        elif key == "py" and latest in tested:
            check("PASS", f"Relate drift: {name}", f"latest {latest} already tested (docs/RELATE_VERSIONS.md)")
        else:
            check("TODO", f"Relate drift: {name}", f"latest is {latest}, pinned {pinned}: run "
                  + ("tools/relate_versions.py with it" if key == "py" else "tools/web_parity.mjs with it"))


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    local()
    if "--offline" not in sys.argv:
        online()
    width = max(len(n) for _, n, _ in results)
    for status, name, detail in results:
        print(f"{status:<5} {name:<{width}}  {detail}")
    fails = sum(s == "FAIL" for s, _, _ in results)
    todos = sum(s == "TODO" for s, _, _ in results)
    print(f"\n{len(results) - fails - todos} pass, {fails} fail, {todos} for a person to finish")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
