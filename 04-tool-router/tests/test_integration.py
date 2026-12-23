"""Against the shared Postgres: the read-only role, and phase 1's exit check."""

import json

import psycopg
import pytest

from router.config import EVAL, REFERENCE, SETS
from router.entities import display
from router.execute import run
from router.gold_plan import gold_plan
from router.graph import connect, load

pytestmark = pytest.mark.integration
CEILING = {"dev": "supply_ceiling.jsonl", "heldout": "supply_ceiling_heldout.jsonl"}


@pytest.fixture(scope="module")
def graph():
    try:
        return load()
    except psycopg.OperationalError:
        pytest.skip("shared Postgres not reachable")


def test_role_cannot_write(graph):
    with connect() as conn, pytest.raises(psycopg.errors.ReadOnlySqlTransaction):
        conn.execute("CREATE TABLE graphrag.should_not_exist (i int)")


@pytest.mark.parametrize("name", list(SETS))
def test_gold_plans_reproduce_03s_perfect_query(graph, name):
    ref = {r["id"]: set(r["answers"]) for r in map(json.loads, (REFERENCE / CEILING[name]).open())}
    for q in map(json.loads, (EVAL / SETS[name]).open()):
        assert {display(k) for k in run(gold_plan(q), graph)} == ref[q["id"]], q["id"]
