"""Check that every quote in docs/research/quotes.json appears verbatim in its source.

    python tools/check_quotes.py [--cache DIR]

The guard against stating things that aren't so. Each source is downloaded (or read from the cache), its text
extracted (PDF via pypdf, HTML stripped of tags), whitespace, ligatures and dashes normalised, and each quote
must occur in it. Where a page is given for a PDF, the quote must be on that page. Exit code 1 if any quote
fails or a source can't be read.

`url` is the official source, the link people follow. Where that site refuses scripts, `check_copy` names a
copy of the same document hosted by a public body, and the text is checked there instead. Where no such copy
exists, `not_fetched` says why and when the quote was last checked; it is reported, not counted as verified.

Needs `pip install pypdf==6.14.2` for PDF sources (later versions stop on NIST IR 7900 at a token limit, and
7.3 extracts the 40 CFR PDF differently) (a maintainer tool, not a runtime
dependency). Downloads are treated as untrusted data: they are only parsed, never executed.
"""

from __future__ import annotations

import hashlib
import html
import io
import json
import re
import ssl
import subprocess
import sys
import tempfile
import unicodedata
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
QUOTES = ROOT / "docs" / "research" / "quotes.json"


def norm(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)               # ligatures (ﬀ -> ff), full-width forms
    text = re.sub(r"[‐-―−]", "-", text)         # dashes
    text = re.sub(r"[‘’]", "'", text)
    text = re.sub(r"[“”]", '"', text)
    text = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", text)         # words hyphenated across a line break
    return re.sub(r"\s+", " ", text).strip()


def fetch(url: str, cache: Path) -> bytes:
    f = cache / hashlib.sha256(url.encode()).hexdigest()[:16]
    if f.exists():
        return f.read_bytes()
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (coldguard quote check)"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            data = r.read()
    except urllib.error.URLError as e:
        # Some servers (energy.gov) send an incomplete certificate chain. Python can't complete it; the system
        # curl usually can (it fetches the missing intermediate). Certificates are still verified.
        if not isinstance(getattr(e, "reason", None), ssl.SSLError):
            raise
        data = subprocess.run(["curl", "-sSfL", "--max-time", "120", "-A", "Mozilla/5.0 (coldguard quote check)",
                               url], capture_output=True, check=True).stdout
    if not data:
        raise ValueError("empty response (the site may be refusing scripts)")
    f.write_bytes(data)
    return data


def pages(data: bytes) -> list[str]:
    if data[:5] == b"%PDF-":
        from pypdf import PdfReader
        return [p.extract_text() or "" for p in PdfReader(io.BytesIO(data)).pages]
    text = re.sub(r"(?is)<(script|style).*?</\1>", " ", data.decode("utf-8", "replace"))
    return [html.unescape(re.sub(r"<[^>]+>", " ", text))]


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = sys.argv[1:]
    cache = Path(args[args.index("--cache") + 1]) if "--cache" in args else Path(tempfile.gettempdir()) / "coldguard-quote-cache"
    cache.mkdir(parents=True, exist_ok=True)
    spec = json.loads(QUOTES.read_text(encoding="utf-8"))
    texts: dict[str, list[str]] = {}
    failed = skipped = 0
    for q in spec["quotes"]:
        if "not_fetched" in q:
            print(f"SKIP  {q['id']:<30} not fetched: {q['not_fetched']}")
            skipped += 1
            continue
        src = q.get("check_copy", q["url"])
        try:
            if src not in texts:
                texts[src] = [norm(p) for p in pages(fetch(src, cache))]
        except Exception as e:                                    # noqa: BLE001
            print(f"FAIL  {q['id']:<30} source unreadable: {type(e).__name__}: {e}")
            failed += 1
            continue
        pg = texts[src]
        want = norm(q["quote"])
        where = [i + 1 for i, t in enumerate(pg) if want in t]
        if not where and want in " ".join(pg):
            where = ["across a page break"]
        ok = bool(where) and (q.get("page") is None or q["page"] in where or len(pg) == 1)
        detail = f"page {where[0]}" if where else "NOT FOUND"
        if where and q.get("page") is not None and q["page"] not in where and len(pg) > 1:
            detail = f"found on page {where[0]}, cited as page {q['page']}"
        via = " (in the check copy)" if "check_copy" in q else ""
        print(f"{'PASS' if ok else 'FAIL'}  {q['id']:<30} {detail}{via}")
        failed += not ok
    print(f"\n{len(spec['quotes']) - failed - skipped}/{len(spec['quotes'])} quotes verified, "
          f"{skipped} not fetched (see SKIP lines); "
          f"{len(spec.get('cited', []))} claim(s) stated in our own words with a link and no quote, because their "
          f"sources' terms don't allow republishing; "
          f"{len(spec.get('unverified', []))} claim(s) listed as unverified and kept out of user-facing text")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
