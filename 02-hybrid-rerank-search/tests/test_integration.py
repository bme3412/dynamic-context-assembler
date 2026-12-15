"""Runs against the real database and models. Skipped unless the corpus has been ingested."""

import math

import pytest

from hybrid_search.config import SETTINGS
from hybrid_search.pipeline import SearchStack

pytestmark = pytest.mark.integration


@pytest.fixture(scope="module")
def components():
    from hybrid_search.components import Components
    from hybrid_search.db import connect, count

    try:
        conn = connect()
    except Exception as e:  # noqa: BLE001
        pytest.skip(f"no database: {e}")
    if count(conn) == 0:
        pytest.skip("corpus not ingested")
    return Components(conn, SETTINGS)


# Common enough words that every retriever returns a full list on any of the datasets.
QUERY = "increased risk over time is associated with higher cost"


def test_every_retriever_returns_candidates(components):
    for r in (components.bm25, components.pg_fts, components.dense):
        hits = r.search(QUERY, 20)
        assert len(hits) == 20, r.name
        assert len({h.doc_id for h in hits}) == 20


def test_full_stack(components):
    c = components
    trace = SearchStack([c.bm25, c.dense], c.docs, c.reranker).search(QUERY, k=5)
    assert len(trace.final) == 5
    scores = [h.score for h in trace.final]
    assert all(math.isfinite(s) for s in scores), "NaN from the cross-encoder: see models.align_weights"
    assert scores == sorted(scores, reverse=True)


def test_reranker_separates_relevant_from_irrelevant(components):
    from hybrid_search.types import Document, Hit

    docs = {
        "yes": Document("yes", "", "Berlin has a population of 3,520,031 registered inhabitants."),
        "no": Document("no", "", "New York City is famous for the Metropolitan Museum of Art."),
    }
    ranked = components.reranker.rerank("How many people live in Berlin?", [Hit("no", 0), Hit("yes", 0)], docs)
    assert ranked[0].doc_id == "yes"
    assert ranked[0].score > 0 > ranked[1].score
