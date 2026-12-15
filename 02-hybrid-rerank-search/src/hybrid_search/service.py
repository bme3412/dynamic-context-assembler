"""What the web API serves: one search with every stage laid out, plus the benchmark.

Kept out of the FastAPI module so it can be tested without HTTP.
"""

from __future__ import annotations

import json
import re
import threading
from collections import OrderedDict
from dataclasses import replace

from .config import SETTINGS, Settings
from .data import Dataset
from .metrics import ndcg_at_k, recall_at_k
from .pipeline import SearchStack
from .text import STOPWORDS, _stemmer, tokenize

MODES = {
    "bm25": {"label": "BM25", "retrievers": ["bm25"]},
    "dense": {"label": "Dense", "retrievers": ["dense"]},
    "hybrid": {"label": "Hybrid", "retrievers": ["bm25", "dense"]},
    "pg_fts": {"label": "Postgres FTS", "retrievers": ["pg_fts"]},
}
DEPTHS = [0, 10, 25, 50]
# The claim the page opens on: dense ranks its abstract #1, BM25 #16, fusion #2, and the
# reranker pushes it out of the top 10, so every stage's behaviour shows in one search.
DEFAULT_QUERY = {"scifact": "1279"}
STAGE_LABELS = {
    "bm25": "BM25",
    "pg_fts": "Postgres FTS",
    "dense": "Dense",
    "fusion": "RRF fusion",
    "rerank": "Cross-encoder",
}
_WORD = re.compile(r"[A-Za-z0-9]+")


def matched_words(text: str, stems: set[str]) -> list[str]:
    """Surface words in `text` that share a stem with the query: what BM25 actually matched."""
    found = {
        w.lower() for w in _WORD.findall(text)
        if len(w) > 1 and w.lower() not in STOPWORDS and _stemmer.stemWord(w.lower()) in stems
    }
    return sorted(found)


class SearchService:
    def __init__(self, components, dataset: Dataset, settings: Settings = SETTINGS, cache_size: int = 256):
        self.c = components
        self.ds = dataset
        self.settings = settings
        self.by_text = {t.strip().lower(): qid for qid, t in dataset.queries.items()}
        self._lock = threading.Lock()  # one psycopg connection and one model: serialise searches
        self._cache: OrderedDict[tuple, dict] = OrderedDict()
        self._cache_size = cache_size

    def warm_up(self) -> None:
        q = next(iter(self.ds.queries.values()))
        self.search({"text": q}, "hybrid", 10)

    def meta(self) -> dict:
        s = self.settings
        queries = sorted(self.ds.queries.items(), key=lambda kv: int(kv[0]) if kv[0].isdigit() else kv[0])
        return {
            "dataset": self.ds.name,
            "documents": len(self.c.docs),
            "queries": [{"id": qid, "text": t, "relevant": len(self.ds.qrels[qid])} for qid, t in queries],
            "modes": [{"id": k, "label": v["label"]} for k, v in MODES.items()],
            "depths": DEPTHS,
            "defaults": {"mode": "hybrid", "depth": s.rerank_depth,
                         "query": DEFAULT_QUERY.get(self.ds.name) if DEFAULT_QUERY.get(self.ds.name) in self.ds.queries
                         else queries[0][0]},
            "models": {"embed": s.embed_model, "rerank": s.rerank_model},
            "candidates": s.candidates,
            "rrfK": s.rrf_k,
            "device": s.device,
        }

    def resolve(self, ref: dict) -> tuple[str | None, str]:
        if "id" in ref:
            qid = str(ref["id"])
            if qid not in self.ds.queries:
                raise ValueError(f"No sample query with id {qid}.")
            return qid, self.ds.queries[qid]
        text = str(ref.get("text", "")).strip()
        if not text:
            raise ValueError("The query is empty.")
        if len(text) > 1000:
            raise ValueError("Keep the query under 1,000 characters.")
        return self.by_text.get(text.lower()), text

    def search(self, ref: dict, mode: str, depth: int) -> dict:
        if mode not in MODES:
            raise ValueError(f"Unknown mode {mode!r}.")
        if depth not in DEPTHS:
            raise ValueError(f"Rerank depth must be one of {DEPTHS}.")
        qid, text = self.resolve(ref)
        key = (text, mode, depth)
        with self._lock:
            if key in self._cache:
                self._cache.move_to_end(key)
                return {**self._cache[key], "cached": True}
            result = self._search(qid, text, mode, depth)
            self._cache[key] = result
            if len(self._cache) > self._cache_size:
                self._cache.popitem(last=False)
        return {**result, "cached": False}

    def _search(self, qid: str | None, text: str, mode: str, depth: int) -> dict:
        c = self.c
        retrievers = [getattr(c, name) for name in MODES[mode]["retrievers"]]
        settings = replace(self.settings, rerank_depth=depth or self.settings.rerank_depth)
        stack = SearchStack(retrievers, c.docs, c.reranker if depth else None, settings)
        trace = stack.search(text, k=10)

        relevant = self.ds.qrels.get(qid) if qid else None
        stages = []
        for name, hits in trace.stages.items():
            ids = [h.doc_id for h in hits]
            stages.append({
                "key": name,
                "label": STAGE_LABELS[name] + (f" (top {depth})" if name == "rerank" else ""),
                "ms": round(trace.timings_ms[name], 1),
                "hits": [{"id": h.doc_id, "score": round(h.score, 4)} for h in hits[: settings.candidates]],
                "metrics": None if relevant is None else {
                    "ndcg10": ndcg_at_k(ids, relevant, 10),
                    "recall10": recall_at_k(ids, relevant, 10),
                    "recall100": recall_at_k(ids, relevant, 100),
                },
            })

        shown = {h.doc_id for h in trace.final}
        for st in stages:
            shown.update(h["id"] for h in st["hits"][:10])
        if relevant:
            shown.update(d for d in relevant if d in c.docs)
        stems = set(tokenize(text))
        docs = {
            d: {"title": c.docs[d].title, "text": c.docs[d].text, "match": matched_words(c.docs[d].passage, stems)}
            for d in sorted(shown)
        }

        return {
            "query": {"id": qid, "text": text, "relevant": sorted(relevant) if relevant else None,
                      "terms": sorted(set(_WORD.findall(text.lower())) - STOPWORDS)},
            "mode": mode,
            "depth": depth,
            "pipeline": stack.name,
            "stages": stages,
            "final": [{"id": h.doc_id, "score": round(h.score, 4)} for h in trace.final],
            "totalMs": round(trace.total_ms, 1),
            "docs": docs,
        }

    def benchmark(self) -> dict | None:
        path = self.settings.results_dir / "ablation.json"
        return json.loads(path.read_text()) if path.exists() else None
