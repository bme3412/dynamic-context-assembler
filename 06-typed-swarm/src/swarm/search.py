"""BM25 over the passages, filterable by company, form and 10-K Item. The agents' `search` tool."""

from __future__ import annotations

import json
import re

from rank_bm25 import BM25Okapi

from .config import PASSAGES

TOKEN = re.compile(r"[a-z0-9]+")
STOP = {"a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "has", "have", "in", "is", "it", "its", "of", "on", "or", "our", "that", "the", "their", "this", "to", "was", "were", "we", "which", "with"}


def tokens(text: str) -> list[str]:
    return [t for t in TOKEN.findall(text.lower()) if t not in STOP]


def load_passages() -> list[dict]:
    return [json.loads(x) for x in PASSAGES.open()]


class Search:
    def __init__(self, passages: list[dict] | None = None):
        self.passages = passages or load_passages()
        self.by_id = {p["id"]: p for p in self.passages}
        self.bm25 = BM25Okapi([tokens(p["text"]) for p in self.passages], k1=0.9, b=0.4)

    def search(self, query: str, company: str | None = None, form: str | None = None,
               item: str | None = None, k: int = 8) -> list[dict]:
        scores = self.bm25.get_scores(tokens(query))
        hits = [(s, p) for s, p in zip(scores, self.passages, strict=True)
                if s > 0 and (company is None or p["ticker"] == company) and (form is None or p["form"] == form)
                and (item is None or p["item"] == item)]
        hits.sort(key=lambda x: -x[0])
        return [{**p, "score": round(float(s), 3)} for s, p in hits[:k]]

    def read(self, passage_id: str) -> dict | None:
        return self.by_id.get(passage_id)
