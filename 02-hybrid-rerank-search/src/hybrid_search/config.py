"""Settings in one place. Everything can be overridden from the environment or the CLI."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")


@dataclass(frozen=True)
class Settings:
    database_url: str = field(
        default_factory=lambda: os.environ.get("DATABASE_URL", "postgresql://localhost:5432/hybrid_search")
    )
    schema: str = "hybrid_search"
    # Which BEIR dataset to search. Each gets its own table and its own results file.
    dataset: str = field(default_factory=lambda: os.environ.get("HYBRID_SEARCH_DATASET", "fiqa"))
    data_dir: Path = PROJECT_ROOT / "data"
    results_dir: Path = PROJECT_ROOT / "results"

    # Bi-encoder for dense retrieval. bge models want an instruction on the query side only.
    embed_model: str = "BAAI/bge-small-en-v1.5"
    embed_dim: int = 384
    query_instruction: str = "Represent this sentence for searching relevant passages: "

    # Cross-encoder: reads (query, passage) together and outputs one relevance logit.
    rerank_model: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"

    # How many candidates each first-stage retriever hands to fusion,
    # how many fused candidates the cross-encoder reads, and the RRF constant.
    candidates: int = 100
    rerank_depth: int = 50
    rrf_k: int = 60

    # torch device for both models. CPU by default: the models are small, and torch's MPS
    # backend crashes on macOS 14.4 (it calls a Metal API added in macOS 15).
    device: str = field(default_factory=lambda: os.environ.get("HYBRID_SEARCH_DEVICE", "cpu"))

    # HNSW search breadth. Must be >= candidates or pgvector silently returns fewer rows.
    hnsw_ef_search: int = 200

    @property
    def table(self) -> str:
        return f"{self.schema}.passages_{self.dataset}"

    @property
    def results_stem(self) -> Path:
        return self.results_dir / f"ablation_{self.dataset}"


SETTINGS = Settings()
