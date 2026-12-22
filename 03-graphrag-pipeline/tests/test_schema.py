"""Phase 0: the schema applies (twice), and one edge goes in and comes back out by a one-hop query."""

import psycopg
import pytest

from graphrag.db import apply_schema, connect

pytestmark = pytest.mark.integration


@pytest.fixture(scope="module")
def conn():
    try:
        c = connect(autocommit=True)
    except psycopg.OperationalError as exc:
        pytest.skip(f"Postgres not reachable at DATABASE_URL: {exc}")
    apply_schema(c)
    apply_schema(c)  # running it again must not fail
    yield c
    c.close()


@pytest.fixture
def tx(conn):
    """Each test runs in a transaction that is rolled back, so the database is left as it was."""
    with conn.transaction(force_rollback=True):
        yield conn


def _seed(c):
    nvda = c.execute(
        "INSERT INTO graphrag.entities (type, name, cik, ticker) "
        "VALUES ('company', 'NVIDIA Corporation', 'TEST-1045810', 'NVDA') RETURNING id"
    ).fetchone()[0]
    person = c.execute(
        "INSERT INTO graphrag.entities (type, name) VALUES ('person', 'Jensen Huang') RETURNING id"
    ).fetchone()[0]
    c.execute(
        "INSERT INTO graphrag.filings (accession, form, filed, company_id) "
        "VALUES ('TEST-0001', 'DEF 14A', '2026-05-01', %s)",
        (nvda,),
    )
    c.execute(
        "INSERT INTO graphrag.chunks (id, accession, section, start_char, end_char, text) "
        "VALUES ('test-chunk', 'TEST-0001', 'director bios', 0, 60, "
        "'Jensen Huang co-founded NVIDIA and has served on our board since 1993.')"
    )
    return nvda, person


INSERT_EDGE = (
    "INSERT INTO graphrag.edges (src_id, rel, dst_id, props, evidence, source_chunk_id) "
    "VALUES (%s, 'DIRECTOR_OF', %s, '{\"since\": 1993}', 'served on our board since 1993', 'test-chunk')"
)


def test_edge_round_trip(tx):
    nvda, person = _seed(tx)
    tx.execute(INSERT_EDGE, (person, nvda))

    row = tx.execute(
        """
        SELECT p.name, e.props->>'since', c.text
        FROM graphrag.edges e
        JOIN graphrag.entities p ON p.id = e.src_id
        JOIN graphrag.chunks c   ON c.id = e.source_chunk_id
        WHERE e.dst_id = %s AND e.rel = 'DIRECTOR_OF'
        """,
        (nvda,),
    ).fetchone()
    assert row[0] == "Jensen Huang"
    assert row[1] == "1993"
    assert "since 1993" in row[2]


def test_same_fact_from_same_chunk_is_rejected(tx):
    nvda, person = _seed(tx)
    tx.execute(INSERT_EDGE, (person, nvda))
    with pytest.raises(psycopg.errors.UniqueViolation), tx.transaction():
        tx.execute(INSERT_EDGE, (person, nvda))


def test_unknown_relation_is_rejected(tx):
    nvda, person = _seed(tx)
    with pytest.raises(psycopg.errors.CheckViolation), tx.transaction():
        tx.execute(
            "INSERT INTO graphrag.edges (src_id, rel, dst_id, source_chunk_id) "
            "VALUES (%s, 'FRIENDS_WITH', %s, 'test-chunk')",
            (person, nvda),
        )
