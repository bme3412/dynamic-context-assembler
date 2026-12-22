"""Postgres connection and schema. The graph is the entities and edges tables in sql/schema.sql."""

from __future__ import annotations

import psycopg
from pgvector.psycopg import register_vector

from .config import SCHEMA_SQL, SETTINGS, Settings

# Drop order respects the foreign keys.
TABLES = ["aliases", "mentions", "edges", "chunks", "filings", "entities"]


def connect(settings: Settings = SETTINGS, autocommit: bool = True) -> psycopg.Connection:
    conn = psycopg.connect(settings.database_url, autocommit=autocommit)
    conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
    register_vector(conn)
    return conn


def apply_schema(conn: psycopg.Connection, settings: Settings = SETTINGS, reset: bool = False) -> None:
    """Create the graphrag schema and tables. Safe to run again; reset=True drops them first."""
    with conn.transaction():
        if reset:
            for table in TABLES:
                conn.execute(f"DROP TABLE IF EXISTS {settings.schema}.{table} CASCADE")
        conn.execute(SCHEMA_SQL.read_text())
