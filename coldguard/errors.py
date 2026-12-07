"""A small, standard set of error codes, aligned with Relate's exit codes.

Every refusal the gateway sends carries one of these in its `code` field, and the CLI exits with the matching
number, so a script can treat ColdGuard and Relate the same way. HOLD is not an error (HTTP 202): the change is
waiting for a person. The CLI exits 3 for it, a number Relate doesn't use.

Fail-safe rule per subsystem:
  graph store unreachable, slow or broken   -> the gateway fails CLOSED: no change passes, controllers keep their
                                               last approved settings and keep cooling (GUARD_UNAVAILABLE / TIMEOUT)
  self-watchdog heartbeat missed            -> same, until a person clears it (GUARD_UNAVAILABLE)
  supervisor or controller refuses a write  -> the decision is still recorded with applied=false (UPSTREAM)
  watchdog loses a fight with an attacker   -> unit put in the `safe` state, people alerted (not a gateway error)
"""

from __future__ import annotations

# code: (Relate exit code it aligns with, HTTP status, meaning)
CODES = {
    "OK": (0, 200, "allowed and applied"),
    "GUARD_UNAVAILABLE": (1, 503, "the guard can't judge right now (store, graph thread or heartbeat); nothing was applied"),
    "BAD_REQUEST": (2, 400, "malformed request"),
    "HELD": (3, 202, "held for a person's approval; nothing applied yet"),
    "CONFLICT": (5, 409, "stale decision or conflicting approval: the graph changed, decide again"),
    "REFUSED": (6, 403, "the change was judged and blocked"),
    "SUSPENDED": (6, 403, "the account is suspended after repeated blocked changes; another person must clear it"),
    "TIMEOUT": (7, 503, "the graph didn't answer in time; nothing was applied"),
    "UPSTREAM": (1, 502, "the supervisor or controller refused the write; the decision is recorded as not applied"),
}


def body(code: str, message: str, **extra) -> dict:
    return {"error": message, "code": code, **extra}


def http(code: str) -> int:
    return CODES[code][1]


def exit_code(code: str) -> int:
    return CODES[code][0]


def for_verdict(verdict: str) -> str:
    return {"ALLOW": "OK", "HOLD": "HELD", "BLOCK": "REFUSED"}[verdict]
