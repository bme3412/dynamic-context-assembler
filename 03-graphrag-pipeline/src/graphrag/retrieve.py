"""Hybrid retrieval over chunks: BM25 (in memory) and bge-small dense (pgvector HNSW), fused by RRF.

Each chunk is indexed with a header naming its company, form and section. Filings say "we" and "our",
so without it a question about one company's board matches every company's director bios.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import psycopg
from rank_bm25 import BM25Okapi

from .config import SETTINGS, Settings
from .text import tokenize


@dataclass(frozen=True)
class Hit:
    chunk_id: str
    score: float


def index_text(company: str, form: str, section: str, text: str) -> str:
    return f"{company} · {form} · {section}\n{text}"


class Embedder:
    def __init__(self, settings: Settings = SETTINGS):
        from sentence_transformers import SentenceTransformer  # slow import, only when embedding

        self.settings = settings
        self.model = SentenceTransformer(settings.embed_model, device="cpu")

    def embed_passages(self, texts: list[str], batch_size: int = 32) -> np.ndarray:
        return self.model.encode(texts, batch_size=batch_size, normalize_embeddings=True,
                                 show_progress_bar=True).astype(np.float32)

    def embed_query(self, query: str) -> np.ndarray:
        return self.model.encode([self.settings.query_instruction + query],
                                 normalize_embeddings=True)[0].astype(np.float32)


class BM25:
    def __init__(self, ids: list[str], texts: list[str], k1: float = 0.9, b: float = 0.4):
        # k1=0.9, b=0.4: the Anserini defaults behind BEIR's BM25 numbers, as in project 02.
        self.ids = ids
        self.index = BM25Okapi([tokenize(t) for t in texts], k1=k1, b=b)

    def search(self, query: str, k: int) -> list[Hit]:
        terms = tokenize(query)
        if not terms:
            return []
        scores = self.index.get_scores(terms)
        top = np.argpartition(-scores, min(k, len(scores) - 1))[:k]
        top = top[np.argsort(-scores[top])]
        return [Hit(self.ids[i], float(scores[i])) for i in top if scores[i] > 0]


def dense_search(conn: psycopg.Connection, vec: np.ndarray, k: int, ef_search: int = 200) -> list[Hit]:
    conn.execute(f"SET hnsw.ef_search = {int(ef_search)}")
    rows = conn.execute(
        "SELECT id, 1 - (embedding <=> %s) FROM graphrag.chunks WHERE embedding IS NOT NULL "
        "ORDER BY embedding <=> %s LIMIT %s", (vec, vec, k)).fetchall()
    return [Hit(r[0], float(r[1])) for r in rows]


def rrf(lists: list[list[Hit]], k: int = 60, limit: int | None = None) -> list[Hit]:
    """Reciprocal rank fusion: score = sum over lists of 1 / (k + rank). Ties broken by id."""
    scores: dict[str, float] = {}
    for hits in lists:
        for rank, h in enumerate(hits, start=1):
            scores[h.chunk_id] = scores.get(h.chunk_id, 0.0) + 1.0 / (k + rank)
    fused = sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))[:limit]
    return [Hit(cid, s) for cid, s in fused]


class HybridRetriever:
    """BM25 and dense each return `depth` candidates; RRF fuses them; the top k are returned."""

    def __init__(self, conn: psycopg.Connection, embedder: Embedder, bm25: BM25, depth: int = 100):
        self.conn, self.embedder, self.bm25, self.depth = conn, embedder, bm25, depth

    def search(self, query: str, k: int = 10) -> dict:
        lexical = self.bm25.search(query, self.depth)
        dense = dense_search(self.conn, self.embedder.embed_query(query), self.depth)
        return {"hits": rrf([lexical, dense], limit=k), "bm25": lexical, "dense": dense}
