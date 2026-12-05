"""Stamp a file with OpenTimestamps using only the pure-Python core library.

The official `ots` client fails on Windows (python-bitcoinlib looks for an OpenSSL DLL). This does what
`ots stamp` does: hash the file, add a random nonce, send the 32-byte digest to public calendar servers and
write <file>.ots. Only the hash leaves the machine. Verify later on any OS with `ots verify` or
https://opentimestamps.org (after `ots upgrade`, once the calendars have committed to Bitcoin, a few hours).
"""

import hashlib
import os
import sys
import urllib.request

from opentimestamps.core.op import OpAppend, OpSHA256
from opentimestamps.core.serialize import BytesDeserializationContext, StreamSerializationContext
from opentimestamps.core.timestamp import DetachedTimestampFile, Timestamp

CALENDARS = ["https://a.pool.opentimestamps.org", "https://b.pool.opentimestamps.org",
             "https://a.pool.eternitywall.com"]


def stamp(path: str) -> list[str]:
    with open(path, "rb") as f:
        file_ts = DetachedTimestampFile.from_fd(OpSHA256(), f)
    nonce_ts = file_ts.timestamp.ops.add(OpAppend(os.urandom(16)))
    merkle = nonce_ts.ops.add(OpSHA256())
    ok = []
    for url in CALENDARS:
        try:
            req = urllib.request.Request(url + "/digest", data=merkle.msg, method="POST",
                                         headers={"Accept": "application/vnd.opentimestamps.v1",
                                                  "User-Agent": "ots-core-stamp"})
            with urllib.request.urlopen(req, timeout=20) as r:
                cal = Timestamp.deserialize(BytesDeserializationContext(r.read()), merkle.msg)
            merkle.merge(cal)
            ok.append(url)
        except Exception as e:      # one calendar down is fine; we need at least one
            print(f"  {url}: {e}", file=sys.stderr)
    if not ok:
        raise SystemExit("no calendar accepted the digest")
    with open(path + ".ots", "wb") as f:
        file_ts.serialize(StreamSerializationContext(f))
    return ok


if __name__ == "__main__":
    p = sys.argv[1]
    print("sha256", hashlib.sha256(open(p, "rb").read()).hexdigest())
    print("accepted by", ", ".join(stamp(p)))
