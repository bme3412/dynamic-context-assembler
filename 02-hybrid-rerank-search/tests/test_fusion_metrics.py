import math

import pytest

from hybrid_search.fusion import rrf
from hybrid_search.metrics import mrr_at_k, ndcg_at_k, percentile, recall_at_k
from hybrid_search.text import tokenize
from hybrid_search.types import Hit


def hits(*ids):
    return [Hit(d, 0.0) for d in ids]


def test_rrf_rewards_appearing_in_both_lists():
    # "b" is 2nd in both lists; "a" and "c" are 1st in one list only.
    fused = rrf([hits("a", "b"), hits("c", "b")], k=60)
    assert fused[0].doc_id == "b"
    assert fused[0].score == pytest.approx(2 / 62)


def test_rrf_ignores_score_scale():
    big = [Hit("a", 1000.0), Hit("b", 999.0)]
    small = [Hit("b", 0.9), Hit("a", 0.1)]
    fused = rrf([big, small])
    assert {h.doc_id for h in fused} == {"a", "b"}
    assert fused[0].score == fused[1].score  # symmetric ranks, scores never consulted


def test_rrf_limit_and_deterministic_ties():
    fused = rrf([hits("z", "y"), hits("y", "z")], limit=1)
    assert [h.doc_id for h in fused] == ["y"]


def test_recall_and_mrr():
    rel = {"a": 1, "b": 1}
    assert recall_at_k(["x", "a", "y"], rel, 3) == 0.5
    assert recall_at_k(["x", "a", "b"], rel, 2) == 0.5
    assert mrr_at_k(["x", "y", "a"], rel) == pytest.approx(1 / 3)
    assert mrr_at_k(["x"], rel) == 0.0


def test_ndcg_perfect_and_worse():
    rel = {"a": 1, "b": 1}
    assert ndcg_at_k(["a", "b", "x"], rel) == pytest.approx(1.0)
    expected = (1 / math.log2(3) + 1 / math.log2(4)) / (1 + 1 / math.log2(3))
    assert ndcg_at_k(["x", "a", "b"], rel) == pytest.approx(expected)
    assert ndcg_at_k(["x"], {}) == 0.0


def test_percentile():
    assert percentile([1, 2, 3, 4, 5], 50) == 3
    assert percentile([0, 10], 95) == pytest.approx(9.5)


def test_tokenize_stems_and_drops_stopwords():
    assert tokenize("The proteins are binding to receptors") == ["protein", "bind", "receptor"]
