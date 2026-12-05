"""Load plc/refrigeration.st into a local OpenPLC Runtime v3 and start it.

    python tools/openplc_load.py [--url http://localhost:8080]

Uses OpenPLC's own web UI routes (login, upload, compile, start), as a person would. The login is the
runtime's factory default (openplc/openplc) on our own isolated instance; set OPENPLC_USER / OPENPLC_PASSWORD
if you changed it. Only for a local test runtime: never point this at a real PLC.
"""

from __future__ import annotations

import argparse
import http.cookiejar
import os
import re
import sys
import time
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROGRAM = ROOT / "plc" / "refrigeration.st"


class OpenPLC:
    def __init__(self, url: str):
        host = urllib.parse.urlparse(url).hostname
        if host not in ("localhost", "127.0.0.1", "::1"):
            raise SystemExit(f"refusing {url}: this tool only talks to a local test runtime")
        self.url = url.rstrip("/")
        self.op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def get(self, path: str) -> str:
        with self.op.open(self.url + path, timeout=30) as r:
            return r.read().decode("utf-8", "replace")

    def post(self, path: str, form: dict, files: dict | None = None) -> str:
        if files:
            b = uuid.uuid4().hex
            parts = []
            for k, v in form.items():
                parts.append(f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
            for k, (name, data) in files.items():
                parts.append(f'--{b}\r\nContent-Disposition: form-data; name="{k}"; filename="{name}"\r\n'
                             f"Content-Type: application/octet-stream\r\n\r\n".encode() + data + b"\r\n")
            body = b"".join(parts) + f"--{b}--\r\n".encode()
            req = urllib.request.Request(self.url + path, data=body,
                                         headers={"Content-Type": f"multipart/form-data; boundary={b}"})
        else:
            req = urllib.request.Request(self.url + path, data=urllib.parse.urlencode(form).encode())
        with self.op.open(req, timeout=60) as r:
            return r.read().decode("utf-8", "replace")

    def login(self, user: str, password: str) -> None:
        page = self.post("/login", {"username": user, "password": password})
        if "Dashboard" not in page and "dashboard" not in page:
            raise SystemExit("OpenPLC login failed")

    def load(self, program: Path, name: str) -> str:
        self.get("/stop_plc")
        page = self.post("/upload-program", {}, {"file": (program.name, program.read_bytes())})
        f = re.search(r"value='(\d+\.st)' id='prog_file'", page)
        if not f:
            raise SystemExit("upload failed: " + page[-400:])
        st = f.group(1)
        self.post("/upload-program-action", {"prog_name": name, "prog_descr": "ColdGuard OpenPLC tier",
                                             "prog_file": st, "epoch_time": str(int(time.time()))})
        self.get("/compile-program?file=" + st)
        deadline = time.time() + 300
        log = ""
        while time.time() < deadline:
            time.sleep(2)
            log = self.get("/compilation-logs")
            if "Compilation finished successfully" in log:
                break
            if re.search(r"error|Error", log) and "finished" in log:
                raise SystemExit("compile failed:\n" + log[-3000:])
        else:
            raise SystemExit("compile timed out:\n" + log[-3000:])
        self.get("/start_plc")
        return st


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:8080")
    a = ap.parse_args()
    plc = OpenPLC(a.url)
    plc.login(os.environ.get("OPENPLC_USER", "openplc"), os.environ.get("OPENPLC_PASSWORD", "openplc"))
    st = plc.load(PROGRAM, "ColdGuard refrigeration")
    time.sleep(2)
    print(f"Loaded {PROGRAM.name} as {st}; runtime {'running' if 'Running' in plc.get('/dashboard') else 'NOT running'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
