"""BM25 over a fixed set of texts."""

from __future__ import annotations

import math
import re
from collections import Counter

STOPWORDS = frozenset(
    ["a", "an", "the", "of", "in", "on", "at", "for", "to", "and", "or", "is", "was", "were", "did", "do", "does", "which", "what", "who", "whom", "when", "how", "that", "it", "its", "their", "his", "her", "by", "with", "from", "as", "be", "been", "has", "have", "had", "can", "could", "you", "me", "tell", "name", "us", "this", "these", "those", "there", "than", "then", "so", "if", "but", "not", "no", "into", "about", "over"]
)
_WORD = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> list[str]:
    return [w for w in _WORD.findall(text.lower())
            if w not in STOPWORDS and (len(w) > 1 or w.isdigit())]


class Bm25Index:
    """Scores stored texts against a query. k1 = 1.2, b = 0.75."""

    def __init__(self, texts: dict[str, str]):
        self.tf: dict[str, Counter] = {}
        self.length: dict[str, int] = {}
        self.df: Counter = Counter()
        total = 0
        for key, text in texts.items():
            terms = tokenize(text)
            counts = Counter(terms)
            self.tf[key] = counts
            self.length[key] = len(terms)
            total += len(terms)
            self.df.update(counts.keys())
        self.n = len(texts)
        self.average = total / max(self.n, 1)

    def score(self, query_terms: list[str], key: str) -> float:
        tf, length, score = self.tf[key], self.length[key], 0.0
        for term in query_terms:
            f = tf.get(term)
            if not f:
                continue
            n = self.df.get(term, 0)
            idf = math.log(1 + (self.n - n + 0.5) / (n + 0.5))
            score += idf * f * 2.2 / (f + 1.2 * (0.25 + 0.75 * length / self.average))
        return score

    def search(self, query: str, limit: int = 5) -> list[tuple[str, float]]:
        terms = list(dict.fromkeys(tokenize(query)))
        scored = [(key, self.score(terms, key)) for key in self.tf]
        scored = [pair for pair in scored if pair[1] > 0]
        return sorted(scored, key=lambda pair: -pair[1])[:limit]
