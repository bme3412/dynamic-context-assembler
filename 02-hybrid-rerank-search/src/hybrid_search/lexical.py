"""Two lexical retrievers.

- `BM25Retriever`: real Okapi BM25 (rank-bm25) over an in-memory inverted index.
- `PostgresFTSRetriever`: Postgres full-text search ranked by `ts_rank_cd`.

They are kept side by side on purpose. `ts_rank_cd` is not BM25: it has no inverse document
frequency, so a common word counts as much as a rare one, and a long document is not penalised
the way BM25's length normalisation does. The ablation table shows what that costs.
"""

from __future__ import annotations

import numpy as np
import psycopg
from rank_bm25 import BM25Okapi

from .config import SETTINGS, Settings
from .text import tokenize
from .types import Document, Hit


class BM25Retriever:
    name = "bm25"

    def __init__(self, docs: list[Document], k1: float = 0.9, b: float = 0.4):
        # k1=0.9, b=0.4 are the Anserini defaults that BEIR's BM25 baselines use.
        self.doc_ids = [d.doc_id for d in docs]
        self.index = BM25Okapi([tokenize(d.passage) for d in docs], k1=k1, b=b)

    def search(self, query: str, k: int) -> list[Hit]:
        terms = tokenize(query)
        if not terms:
            return []
        scores = self.index.get_scores(terms)
        top = np.argpartition(-scores, min(k, len(scores) - 1))[:k]
        top = top[np.argsort(-scores[top])]
        return [Hit(self.doc_ids[i], float(scores[i])) for i in top if scores[i] > 0]


class PostgresFTSRetriever:
    name = "pg_fts"

    def __init__(self, conn: psycopg.Connection, settings: Settings = SETTINGS):
        self.conn = conn
        self.settings = settings

    def search(self, query: str, k: int) -> list[Hit]:
        # plainto_tsquery ANDs every term, which returns almost nothing for a sentence-long
        # query. Swapping & for | turns it into an OR query, so any shared term is a match
        # and ts_rank_cd does the ordering.
        rows = self.conn.execute(
            f"""
            WITH q AS (
                SELECT replace(plainto_tsquery('english', %(q)s)::text, '&', '|')::tsquery AS tsq
            )
            SELECT doc_id, ts_rank_cd(tsv, q.tsq) AS score
            FROM {self.settings.schema}.passages, q
            WHERE q.tsq IS NOT NULL AND tsv @@ q.tsq
            ORDER BY score DESC, doc_id
            LIMIT %(k)s
            """,
            {"q": query, "k": k},
        ).fetchall()
        return [Hit(doc_id, float(score)) for doc_id, score in rows]
