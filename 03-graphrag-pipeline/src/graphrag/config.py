"""Settings read from the environment, with .env in the project folder loaded first."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")
load_dotenv(PROJECT_ROOT.parent / ".env")  # projects/.env holds the shared OPENAI_API_KEY

SCHEMA_SQL = PROJECT_ROOT / "sql" / "schema.sql"


@dataclass(frozen=True)
class Settings:
    database_url: str = field(
        default_factory=lambda: os.environ.get(
            "DATABASE_URL", "postgresql://postgres:postgres@localhost:5435/applied_ai"
        )
    )
    schema: str = "graphrag"
    embed_dim: int = 384  # bge-small-en-v1.5
    embed_model: str = "BAAI/bge-small-en-v1.5"
    # bge was trained with this instruction on queries only; passages go in bare.
    query_instruction: str = "Represent this sentence for searching relevant passages: "
    llm_model: str = field(default_factory=lambda: os.environ.get("OPENAI_MODEL", "gpt-4.1-mini"))


SETTINGS = Settings()
