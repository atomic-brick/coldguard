"""Gateway accounts: salted password hashes, failed-login lockout, and suspension of accounts that probe.

A stolen, valid login is ColdGuard's main threat, so the graph checks, not the login, are what stop harm. This
module is the layer in front of them:

  - passwords are kept only as salted scrypt hashes (Python's hashlib), compared in constant time;
  - after MAX_FAILURES wrong passwords an account is locked for LOCKOUT_S seconds;
  - an account whose changes are BLOCKed PROBE_BLOCKS times within PROBE_WINDOW_MIN minutes is suspended: it is
    probing for the edge of what the graph allows. Every further request from it, reads included, is refused
    until another person with authority at the site clears it, and it can't log in meanwhile;
  - a suspension ends every session the account had: each account has a session epoch, stamped into its tokens
    and raised by a suspension, so clearing the suspension does not revive a token that may have been stolen.

Tokens and their expiry live in each site gateway; lockout and suspension are shared by all sites of one
gateway, so probing one store suspends the account everywhere.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
import threading
import time
from collections import deque
from datetime import datetime, timedelta
from typing import Callable

SCRYPT = {"n": 2 ** 14, "r": 8, "p": 1}
TOKEN_TTL_S = 8 * 3600            # a login lasts one shift
MAX_FAILURES = 5
LOCKOUT_S = 15 * 60
PROBE_BLOCKS = 3                  # this many BLOCKs ...
PROBE_WINDOW_MIN = 15             # ... this close together is probing
_DUMMY_SALT = secrets.token_bytes(16)


def _hash(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode("utf-8"), salt=salt, maxmem=64 * 1024 * 1024, **SCRYPT)


class Accounts:
    def __init__(self, passwords: dict[str, str], now: Callable[[], float] = time.monotonic):
        self.now = now
        self._lock = threading.Lock()
        self._hashed: dict[str, tuple[bytes, bytes]] = {}
        self._failures: dict[str, int] = {}
        self._locked_until: dict[str, float] = {}
        self._blocks: dict[str, deque] = {}
        self.suspended: dict[str, str] = {}          # person -> why
        self._epoch: dict[str, int] = {}             # person -> session epoch; a token from an older one is dead
        for person, password in passwords.items():
            self.add(person, password)

    def add(self, person: str, password: str) -> None:
        salt = secrets.token_bytes(16)
        self._hashed[person] = (salt, _hash(password, salt))

    def check(self, person: str, password: str) -> str | None:
        """None if the password is right; otherwise why the login is refused."""
        with self._lock:
            if self._locked_until.get(person, 0) > self.now():
                return "account locked after repeated failed logins; try again later"
        salt, want = self._hashed.get(person, (_DUMMY_SALT, b""))
        ok = bool(password) and hmac.compare_digest(_hash(password, salt), want) and person in self._hashed
        with self._lock:
            if ok:
                self._failures.pop(person, None)
                if person in self.suspended:     # told only to someone who knows the password
                    return (f"account suspended ({self.suspended[person]}); another person with authority at the "
                            "site must clear it before it can log in")
                return None
            n = self._failures[person] = self._failures.get(person, 0) + 1
            if n >= MAX_FAILURES:
                self._locked_until[person] = self.now() + LOCKOUT_S
                self._failures[person] = 0
        return "bad credentials"

    def note(self, person: str, verdict: str, at: datetime) -> bool:
        """Count a BLOCK against the person. True if this one suspends the account."""
        if verdict != "BLOCK":
            return False
        with self._lock:
            q = self._blocks.setdefault(person, deque())
            q.append(at)
            while q and q[0] < at - timedelta(minutes=PROBE_WINDOW_MIN):
                q.popleft()
            if len(q) >= PROBE_BLOCKS and person not in self.suspended:
                self.suspended[person] = (f"{len(q)} changes blocked within {PROBE_WINDOW_MIN} min: probing for "
                                          "the edge of what the graph allows")
                self._epoch[person] = self._epoch.get(person, 0) + 1      # every existing session ends
                return True
        return False

    def epoch(self, person: str) -> int:
        """The session epoch a token issued now carries."""
        with self._lock:
            return self._epoch.get(person, 0)

    def clear(self, person: str) -> None:
        with self._lock:
            self.suspended.pop(person, None)
            self._blocks.pop(person, None)
