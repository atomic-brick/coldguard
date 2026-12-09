"""`coldguard graph-value` and docs/GRAPH_VALUE.md: each relationship changes its case's verdict.

Pins every case's verdict with the whole graph and without its relationship, and the check that decides it, so
the documentation can't drift from what the decision core does.
"""

import pytest

from coldguard import graphvalue

EXPECTED = [   # (check, story starts with, with the graph, without it, the check named in the "with" headline)
    ("C1 contents", "Contractor P4", "BLOCK", "ALLOW", "C1"),
    ("C1 country rule", "Store manager P1 sets milk", "BLOCK", "HOLD", "C1"),
    ("C1 country rule", "Store manager P2 sets milk", "ALLOW", "HOLD", None),
    ("C2 shared rack", "Store manager P1 starts a defrost", "HOLD", "ALLOW", "C2"),
    ("C6 fleet pattern", "The same setpoint", "BLOCK", "ALLOW", "C6"),
    ("C5 authority", "Supermarket manager P1", "BLOCK", "ALLOW", "C5"),
    ("C5 delegation expiry", "Night supervisor P6", "BLOCK", "ALLOW", "C5"),
    ("C5 AI agent", "AI agent A1", "BLOCK", "ALLOW", "C5"),
    ("C4 maintenance window", "Lab manager P3", "HOLD", "ALLOW", "C4"),
]


@pytest.fixture(scope="module")
def rows():
    return graphvalue.run()


def test_every_case_is_pinned(rows):
    assert [(r["check"], r["story"].split(" ")[0]) for r in rows] == [(c, s.split(" ")[0]) for c, s, *_ in EXPECTED]


@pytest.mark.parametrize("i", range(len(EXPECTED)), ids=[f"{c}: {s}" for c, s, *_ in EXPECTED])
def test_the_relationship_changes_the_verdict(rows, i):
    check, story, with_graph, without, decided_by = EXPECTED[i]
    r = rows[i]
    assert r["check"] == check and r["story"].startswith(story)
    assert (r["with"]["verdict"], r["without"]["verdict"]) == (with_graph, without), r
    if decided_by:
        assert r["with"]["headline"].startswith(decided_by + " "), r["with"]["headline"]


def test_the_country_cases_take_their_rule_from_the_sites_country(rows):
    us = rows[1]["with"]["paths"][0]
    assert us[-2:] == ["fda_cold_hold", "US"]
    assert all("no temperature rule for this product" in rows[i]["without"]["headline"] for i in (1, 2))
