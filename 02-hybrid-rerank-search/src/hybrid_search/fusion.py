"""Reciprocal rank fusion.

BM25 scores are unbounded and corpus-dependent; cosine similarities sit in a narrow band near
0.5–0.9. Adding them directly lets whichever scale is larger win. RRF ignores the scores and
uses only each document's rank in each list:

    score(d) = Σ_lists 1 / (k + rank_list(d))        rank starts at 1

k = 60 (Cormack et al., 2009) flattens the curve so that being ranked 1st versus 5th matters
less than appearing in both lists at all.
"""

from __future__ import annotations

from collections.abc import Sequence

from .types import Hit


def rrf(ranked_lists: Sequence[Sequence[Hit]], k: int = 60, limit: int | None = None) -> list[Hit]:
    scores: dict[str, float] = {}
    for hits in ranked_lists:
        for rank, hit in enumerate(hits, start=1):
            scores[hit.doc_id] = scores.get(hit.doc_id, 0.0) + 1.0 / (k + rank)
    # Ties broken by doc id so results are deterministic.
    fused = sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))
    if limit is not None:
        fused = fused[:limit]
    return [Hit(doc_id, score) for doc_id, score in fused]
