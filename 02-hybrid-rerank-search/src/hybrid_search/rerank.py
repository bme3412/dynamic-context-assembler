"""Cross-encoder reranking.

A bi-encoder embeds query and passage separately and compares two vectors, so the passage
vector is computed once at ingest. A cross-encoder feeds `[CLS] query [SEP] passage` through
one transformer and lets every query token attend to every passage token. That is far more
accurate and far more expensive: one forward pass per (query, candidate) pair, at query time.
So it only ever sees a short list someone else retrieved.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from .config import SETTINGS, Settings
from .models import align_weights
from .types import Document, Hit


class Reranker:
    def __init__(self, settings: Settings = SETTINGS, max_length: int = 512):
        from sentence_transformers import CrossEncoder  # slow import, so deferred

        self.model = CrossEncoder(settings.rerank_model, max_length=max_length, device=settings.device)
        align_weights(self.model.model)

    def rerank(self, query: str, candidates: Sequence[Hit], docs: Mapping[str, Document],
               batch_size: int = 32) -> list[Hit]:
        if not candidates:
            return []
        pairs = [(query, docs[h.doc_id].passage) for h in candidates]
        scores = self.model.predict(pairs, batch_size=batch_size, show_progress_bar=False)
        reranked = sorted(zip(candidates, scores), key=lambda cs: (-float(cs[1]), cs[0].doc_id))
        return [Hit(h.doc_id, float(s)) for h, s in reranked]
