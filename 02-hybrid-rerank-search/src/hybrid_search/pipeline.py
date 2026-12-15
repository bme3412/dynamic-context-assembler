"""The search stack: first-stage retrievers → RRF fusion → cross-encoder rerank.

Every call returns a `SearchTrace` with each stage's ranked list and wall-clock time, so you
can see where a result came from and what each stage cost.
"""

from __future__ import annotations

import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Protocol

from .config import SETTINGS, Settings
from .fusion import rrf
from .types import Document, Hit


class Retriever(Protocol):
    name: str

    def search(self, query: str, k: int) -> list[Hit]: ...


class CrossEncoderLike(Protocol):
    def rerank(self, query: str, candidates: Sequence[Hit], docs: Mapping[str, Document]) -> list[Hit]: ...


@dataclass
class SearchTrace:
    query: str
    stages: dict[str, list[Hit]] = field(default_factory=dict)
    timings_ms: dict[str, float] = field(default_factory=dict)
    final: list[Hit] = field(default_factory=list)

    @property
    def total_ms(self) -> float:
        return sum(self.timings_ms.values())


class _Timer:
    def __init__(self, trace: SearchTrace, stage: str):
        self.trace, self.stage = trace, stage

    def __enter__(self):
        self.t0 = time.perf_counter()

    def __exit__(self, *exc):
        self.trace.timings_ms[self.stage] = (time.perf_counter() - self.t0) * 1000


class SearchStack:
    def __init__(
        self,
        retrievers: Sequence[Retriever],
        docs: Mapping[str, Document],
        reranker: CrossEncoderLike | None = None,
        settings: Settings = SETTINGS,
    ):
        if not retrievers:
            raise ValueError("need at least one retriever")
        self.retrievers = list(retrievers)
        self.docs = docs
        self.reranker = reranker
        self.settings = settings

    @property
    def name(self) -> str:
        base = "+".join(r.name for r in self.retrievers)
        if len(self.retrievers) > 1:
            base = f"rrf({base})"
        return f"{base} → rerank@{self.settings.rerank_depth}" if self.reranker else base

    def search(self, query: str, k: int = 10) -> SearchTrace:
        s = self.settings
        trace = SearchTrace(query)

        for r in self.retrievers:
            with _Timer(trace, r.name):
                trace.stages[r.name] = r.search(query, s.candidates)

        if len(self.retrievers) > 1:
            with _Timer(trace, "fusion"):
                trace.stages["fusion"] = rrf(
                    [trace.stages[r.name] for r in self.retrievers], k=s.rrf_k, limit=s.candidates
                )
            candidates = trace.stages["fusion"]
        else:
            candidates = trace.stages[self.retrievers[0].name]

        if self.reranker is not None:
            head = candidates[: s.rerank_depth]
            with _Timer(trace, "rerank"):
                reranked = self.reranker.rerank(query, head, self.docs)
            # Candidates beyond the rerank depth keep their first-stage order, after the
            # reranked head, so recall@100 still means something.
            trace.stages["rerank"] = reranked + list(candidates[s.rerank_depth:])
            candidates = trace.stages["rerank"]

        trace.final = list(candidates[:k])
        return trace
