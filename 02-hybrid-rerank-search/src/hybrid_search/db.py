"""Postgres storage: one table holds the text, a generated tsvector and the embedding."""

from __future__ import annotations

from collections.abc import Iterable

import numpy as np
import psycopg
from pgvector.psycopg import register_vector

from .config import SETTINGS, Settings
from .types import Document


def connect(settings: Settings = SETTINGS) -> psycopg.Connection:
    conn = psycopg.connect(settings.database_url, autocommit=True)
    conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
    register_vector(conn)
    return conn


def create_schema(conn: psycopg.Connection, settings: Settings = SETTINGS, reset: bool = False) -> None:
    s = settings.schema
    if reset:
        conn.execute(f"DROP TABLE IF EXISTS {s}.passages")
    conn.execute(f"CREATE SCHEMA IF NOT EXISTS {s}")
    conn.execute(
        f"""
        CREATE TABLE IF NOT EXISTS {s}.passages (
            doc_id    text PRIMARY KEY,
            title     text NOT NULL,
            body      text NOT NULL,
            -- Title weighted A, body D, so a term in the title counts for more in ts_rank_cd.
            tsv       tsvector GENERATED ALWAYS AS (
                          setweight(to_tsvector('english', title), 'A') ||
                          setweight(to_tsvector('english', body),  'D')
                      ) STORED,
            embedding vector({settings.embed_dim}) NOT NULL
        )
        """
    )


def create_indexes(conn: psycopg.Connection, settings: Settings = SETTINGS) -> None:
    s = settings.schema
    conn.execute(f"CREATE INDEX IF NOT EXISTS passages_tsv_gin ON {s}.passages USING gin (tsv)")
    # Embeddings are L2-normalized, so cosine distance ranks the same as inner product.
    conn.execute(
        f"""CREATE INDEX IF NOT EXISTS passages_embedding_hnsw ON {s}.passages
            USING hnsw (embedding vector_cosine_ops) WITH (m = 16, ef_construction = 64)"""
    )
    conn.execute(f"ANALYZE {s}.passages")


def insert(
    conn: psycopg.Connection,
    docs: Iterable[Document],
    embeddings: np.ndarray,
    settings: Settings = SETTINGS,
) -> int:
    rows = [(d.doc_id, d.title, d.text, emb) for d, emb in zip(docs, embeddings, strict=True)]
    with conn.cursor() as cur, cur.copy(
        f"COPY {settings.schema}.passages (doc_id, title, body, embedding) FROM STDIN WITH (FORMAT BINARY)"
    ) as copy:
        copy.set_types(["text", "text", "text", "vector"])
        for row in rows:
            copy.write_row(row)
    return len(rows)


def count(conn: psycopg.Connection, settings: Settings = SETTINGS) -> int:
    try:
        return conn.execute(f"SELECT count(*) FROM {settings.schema}.passages").fetchone()[0]
    except psycopg.errors.UndefinedTable:
        return 0


def load_documents(conn: psycopg.Connection, settings: Settings = SETTINGS) -> list[Document]:
    rows = conn.execute(f"SELECT doc_id, title, body FROM {settings.schema}.passages ORDER BY doc_id")
    return [Document(*r) for r in rows]
