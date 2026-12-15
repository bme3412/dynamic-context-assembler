"""Dense retrieval: embed the query with a bi-encoder, then nearest neighbours in pgvector."""

from __future__ import annotations

import numpy as np
import psycopg

from .config import SETTINGS, Settings
from .models import align_weights
from .types import Hit


class Embedder:
    def __init__(self, settings: Settings = SETTINGS):
        from sentence_transformers import SentenceTransformer  # slow import, so deferred

        self.settings = settings
        self.model = SentenceTransformer(settings.embed_model, device=settings.device)
        align_weights(self.model)

    def embed_documents(self, texts: list[str], batch_size: int = 64) -> np.ndarray:
        return self.model.encode(
            texts, batch_size=batch_size, normalize_embeddings=True, show_progress_bar=True
        ).astype(np.float32)

    def embed_query(self, query: str) -> np.ndarray:
        # bge was trained with an instruction prefix on queries only; documents go in bare.
        text = self.settings.query_instruction + query
        return self.model.encode([text], normalize_embeddings=True)[0].astype(np.float32)


class DenseRetriever:
    name = "dense"

    def __init__(self, conn: psycopg.Connection, embedder: Embedder, settings: Settings = SETTINGS,
                 exact: bool = False):
        self.conn = conn
        self.embedder = embedder
        self.settings = settings
        self.exact = exact
        conn.execute(f"SET hnsw.ef_search = {int(settings.hnsw_ef_search)}")

    def search(self, query: str, k: int) -> list[Hit]:
        return self.search_vector(self.embedder.embed_query(query), k)

    def search_vector(self, vec: np.ndarray, k: int) -> list[Hit]:
        sql = f"""
            SELECT doc_id, 1 - (embedding <=> %(v)s) AS similarity
            FROM {self.settings.schema}.passages
            ORDER BY embedding <=> %(v)s
            LIMIT %(k)s
        """
        if self.exact:
            # Turn the index off inside a transaction: a full scan gives the true nearest
            # neighbours, which is the yardstick for HNSW's approximate recall.
            with self.conn.transaction():
                self.conn.execute("SET LOCAL enable_indexscan = off")
                rows = self.conn.execute(sql, {"v": vec, "k": k}).fetchall()
        else:
            rows = self.conn.execute(sql, {"v": vec, "k": k}).fetchall()
        return [Hit(doc_id, float(sim)) for doc_id, sim in rows]
