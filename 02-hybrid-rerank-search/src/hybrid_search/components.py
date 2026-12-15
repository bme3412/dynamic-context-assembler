"""Wire up the real retrievers and models from an ingested database."""

from __future__ import annotations

from dataclasses import dataclass
from functools import cached_property

import psycopg

from .config import SETTINGS, Settings
from .db import connect, count, load_documents
from .dense import DenseRetriever, Embedder
from .lexical import BM25Retriever, PostgresFTSRetriever
from .rerank import Reranker
from .types import Document


@dataclass
class Components:
    conn: psycopg.Connection
    settings: Settings = SETTINGS

    @classmethod
    def open(cls, settings: Settings = SETTINGS) -> Components:
        conn = connect(settings)
        if count(conn, settings) == 0:
            raise SystemExit(f"No {settings.dataset} passages in the database. Run `hybrid-search ingest --dataset {settings.dataset}` first.")
        return cls(conn, settings)

    @cached_property
    def docs(self) -> dict[str, Document]:
        return {d.doc_id: d for d in load_documents(self.conn, self.settings)}

    @cached_property
    def bm25(self) -> BM25Retriever:
        return BM25Retriever(list(self.docs.values()))

    @cached_property
    def pg_fts(self) -> PostgresFTSRetriever:
        return PostgresFTSRetriever(self.conn, self.settings)

    @cached_property
    def embedder(self) -> Embedder:
        return Embedder(self.settings)

    @cached_property
    def dense(self) -> DenseRetriever:
        return DenseRetriever(self.conn, self.embedder, self.settings)

    @cached_property
    def reranker(self) -> Reranker:
        return Reranker(self.settings)

    @property
    def device(self) -> str:
        return str(self.embedder.model.device)
