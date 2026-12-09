"""The committed graph artefacts and the connected-context queries the demo relies on."""

import shutil

import pytest

from coldguard import cli, graphio, store


@pytest.fixture(scope="module")
def seeded(tmp_path_factory):
    path = tmp_path_factory.mktemp("graph") / "seed_store"
    conn = graphio.connect(path)
    graphio.load_seed(conn, store.SEED.read_text(encoding="utf-8"))
    yield conn
    conn.close()


def counts(conn):
    return cli._counts(conn)


def test_snapshot_and_seed_agree(seeded, tmp_path):
    shutil.copy(store.FLEET_RL, tmp_path / "fleet.rl")
    snap = graphio.connect(tmp_path / "fleet.rl", read_only=True)
    try:
        assert counts(snap) == counts(seeded)
        labels = "MATCH (n) UNWIND labels(n) AS l RETURN l, count(*) AS c ORDER BY l"
        assert snap.execute(labels).fetchall() == seeded.execute(labels).fetchall()
    finally:
        snap.close()


def test_seed_leaves_no_scaffolding(seeded):
    assert seeded.execute("MATCH (n:_Seed) RETURN count(n) AS c").fetchall()[0]["c"] == 0


def test_rebuild_is_deterministic(tmp_path):
    store.build(tmp_path / "f.rl", tmp_path / "seed.cypher", tmp_path / "devices.json")
    assert (tmp_path / "seed.cypher").read_text(encoding="utf-8") == store.SEED.read_text(encoding="utf-8")
    assert (tmp_path / "devices.json").read_text(encoding="utf-8") == store.DEVICES.read_text(encoding="utf-8")


def test_contents_query_reaches_the_regulation(seeded):
    row = seeded.execute(cli.CONTENTS_QUERY, {"unit": "U07"}).fetchall()[0]
    assert (row["batch"], row["requirement"], row["min_c"], row["max_c"]) == ("B17", "edqm_rbc", 2.0, 6.0)
    assert "EDQM" in row["source"]


def test_every_stocked_unit_has_a_requirement_in_its_country(seeded):
    q = """MATCH (st:Store)-[:HAS_RACK]->(:Rack)-[:COOLS]->(u:Unit)-[:HOLDS]->(b:Batch)
           WHERE NOT EXISTS { (b)-[:OF]->(:Product)-[:IN]->(:Category)-[:REQUIRES]->(:Requirement)
                              -[:APPLIES_IN]->(:Jurisdiction)<-[:IN_COUNTRY]-(st) }
           RETURN u.id AS unit, b.id AS batch"""
    assert seeded.execute(q).fetchall() == []


def test_the_same_product_gets_its_own_countrys_rule(seeded):
    """Milk is chilled food in both supermarkets, but S1 is in the US and S2 in England."""
    from coldguard import decide as core
    us, uk = core.contents(seeded, "U01")[0], core.contents(seeded, "U05")[0]
    assert (us["product"], us["requirement"], us["max_c"], us["country"]) == ("Whole milk 1 L", "fda_cold_hold", 5.0, "US")
    assert (uk["product"], uk["requirement"], uk["max_c"], uk["country"]) == ("Whole milk 1 L", "uk_chill", 8.0, "GB-ENG")


def test_cellular_modem_bypasses_the_gateway(seeded):
    q = """MATCH p = (:NetNode {id: 'Internet'})-[:ROUTES_TO]->+(:NetNode {id: 'SUP-S2'})
           WHERE none(n IN nodes(p) WHERE n.kind = 'gateway')
           RETURN [n IN nodes(p) | n.id] AS path"""
    paths = [r["path"] for r in seeded.execute(q).fetchall()]
    assert ["Internet", "Modem4G-S2", "LAN-S2", "SUP-S2"] in paths


def test_demo_command_runs(capsys):
    assert cli.main(["demo", "--speed", "600"]) == 0
    out = capsys.readouterr().out
    assert "154 nodes" in out and "edqm_rbc" in out and "Demo OK" in out
