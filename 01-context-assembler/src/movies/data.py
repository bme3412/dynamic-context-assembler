"""Loads the prepared dataset and builds the search indexes.

The dataset is data/derived/prototype.json, written by scripts/build_prototype.py.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from context_assembler import Bm25Index

ROOT = Path(__file__).resolve().parents[2]
DATASET = ROOT / "data" / "derived" / "prototype.json"


@dataclass
class Store:
    raw: dict
    docs: dict[str, dict]
    questions: list[dict]
    tools: list[dict]
    awards: list[list]
    pages: Bm25Index = field(repr=False, default=None)
    passages: Bm25Index = field(repr=False, default=None)

    def page_text(self, key: str) -> str:
        return "\n".join(p[0] for p in self.docs[key]["p"])

    def passage(self, key: str, index: int) -> tuple[str, int]:
        text, n, _ = self.docs[key]["p"][index]
        return text, n


@lru_cache(maxsize=1)
def store() -> Store:
    if not DATASET.exists():
        raise FileNotFoundError(
            f"{DATASET} is missing. Run scripts/extract_pages.py and scripts/build_prototype.py first."
        )
    raw = json.loads(DATASET.read_text())
    s = Store(raw=raw, docs=raw["docs"], questions=raw["questions"], tools=raw["tools"], awards=raw["awards"])
    s.pages = Bm25Index({key: s.page_text(key) for key in s.docs})
    s.passages = Bm25Index({f"{key}:{i}": p[0] for key, d in s.docs.items() for i, p in enumerate(d["p"])})
    return s
