"""Keyed, forward-evolving audit chain for Evaluations (SCOPE §0, §6).

Every Evaluation carries   seq, prev_hash, hash = HMAC(key_seq, prev_hash || canonical record).
After each entry the key evolves one way, key_{n+1} = SHA-256("evolve" || key_n), and the old key is gone.
Someone who later steals the current key can't rewrite earlier entries without the chain breaking under the
auditor's copy of key_0. Checkpoints (head hash at a sequence number) are appended to a file outside the store
and can be posted anywhere third-party-timestamped.

What this proves, honestly: the log hasn't been edited since it was written, as long as key_0 and the anchored
checkpoints are kept apart from the store. key_0 is written once to the auditor's folder, not to the chain's own
folder (COLDGUARD_AUDITOR_DIR, default runtime/auditor/): in a deployment that folder belongs on another machine
or removable media, because anyone holding key_0 can recompute every key and rewrite the whole log. It does not prove the inputs were true. Replaying a scenario proves
reproducibility, not authenticity.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
from pathlib import Path

GENESIS = "0" * 64
CHECKPOINT_EVERY = 10


def canonical(record: dict) -> bytes:
    return json.dumps(record, sort_keys=True, separators=(",", ":"), default=str).encode()


def key0_path(directory: Path) -> Path:
    """Where the auditor's copy of key_0 for the chain in `directory` lives: outside that directory."""
    directory = Path(directory)
    base = os.environ.get("COLDGUARD_AUDITOR_DIR")
    return (Path(base) if base else directory.parent.parent / "auditor") / directory.name / "audit_key0.hex"


def evolve(key: bytes) -> bytes:
    return hashlib.sha256(b"evolve" + key).digest()


class Chain:
    """Holds the current key (outside the graph) and appends entries."""

    def __init__(self, directory: Path):
        self.dir = Path(directory)
        self.dir.mkdir(parents=True, exist_ok=True)
        self._state = self.dir / "audit_state.json"
        self._k0 = key0_path(self.dir)                   # the auditor's copy, outside the chain's own folder
        self.checkpoints = self.dir / "checkpoints.jsonl"
        if not self._state.exists():
            k0 = secrets.token_bytes(32)
            self._k0.parent.mkdir(parents=True, exist_ok=True)
            self._k0.write_text(k0.hex())
            self._save(k0, 0, GENESIS)

    def _save(self, key: bytes, seq: int, head: str) -> None:
        self._state.write_text(json.dumps({"key": key.hex(), "seq": seq, "head": head}))

    def _load(self):
        st = json.loads(self._state.read_text())
        return bytes.fromhex(st["key"]), st["seq"], st["head"]

    @property
    def key0(self) -> bytes:
        return bytes.fromhex(self._k0.read_text())

    def seal(self, record: dict) -> dict:
        """Return {seq, prev_hash, hash} for the next entry and evolve the key."""
        key, seq, head = self._load()
        seq += 1
        digest = hmac.new(key, head.encode() + canonical(record), hashlib.sha256).hexdigest()
        self._save(evolve(key), seq, digest)
        return {"seq": seq, "prev_hash": head, "hash": digest}

    def checkpoint(self, at: str) -> dict:
        _, seq, head = self._load()
        cp = {"seq": seq, "head_hash": head, "at": at}
        with self.checkpoints.open("a", encoding="utf-8") as f:
            f.write(json.dumps(cp) + "\n")
        return cp


def entry_record(ev: dict) -> dict:
    """The fields an Evaluation's hash covers."""
    return {k: ev[k] for k in ("id", "verdict", "status", "headline", "detail", "at")}


def verify(conn, key0: bytes, checkpoints: Path | None = None) -> tuple[bool, str]:
    """Recompute the whole chain from key_0. Returns (ok, message)."""
    rows = conn.execute(          # decisions (Evaluation) and sealed inventory changes (Change) share one chain
        "MATCH (e) WHERE (e:Evaluation OR e:Change) AND e.seq IS NOT NULL "
        "RETURN e.id AS id, e.verdict AS verdict, e.status AS status, e.headline AS headline, "
        "e.detail AS detail, e.at_iso AS at, e.seq AS seq, e.prev_hash AS prev_hash, e.hash AS hash "
        "ORDER BY e.seq").fetchall()
    key, head = key0, GENESIS
    heads = {0: GENESIS}
    for i, r in enumerate(rows, start=1):
        if r["seq"] != i:
            return False, f"sequence gap at {i} (found {r['seq']}): an entry was deleted"
        if r["prev_hash"] != head:
            return False, f"{r['id']}: prev_hash does not match entry {i - 1}"
        rec = entry_record({**r, "at": r["at"]})
        want = hmac.new(key, head.encode() + canonical(rec), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(want, r["hash"]):
            return False, f"{r['id']}: hash mismatch, the entry was edited"
        head, key = want, evolve(key)
        heads[i] = head
    if checkpoints and checkpoints.exists():
        for line in checkpoints.read_text(encoding="utf-8").splitlines():
            cp = json.loads(line)
            if cp["seq"] > len(rows):
                return False, f"checkpoint at {cp['seq']} but only {len(rows)} entries: entries were removed"
            if heads[cp["seq"]] != cp["head_hash"]:
                return False, f"checkpoint {cp['seq']} does not match the chain"
    return True, f"{len(rows)} entries verified"
