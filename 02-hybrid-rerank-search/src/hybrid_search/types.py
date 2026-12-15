from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Hit:
    """One ranked result. `score` is only comparable within the stage that produced it."""

    doc_id: str
    score: float


@dataclass(frozen=True)
class Document:
    doc_id: str
    title: str
    text: str

    @property
    def passage(self) -> str:
        """What every stage indexes and the reranker reads: title, then body."""
        return f"{self.title}. {self.text}" if self.title else self.text
