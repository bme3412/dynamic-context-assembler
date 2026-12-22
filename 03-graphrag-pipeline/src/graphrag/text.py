"""Tokenizer for BM25: lowercase, split on non-alphanumerics, drop stopwords, stem. Copied from project 02."""

from __future__ import annotations

import re
import unicodedata

import snowballstemmer

_TOKEN = re.compile(r"[a-z0-9]+")
_stemmer = snowballstemmer.stemmer("english")

# The NLTK English list, close to Postgres's english.stop.
STOPWORDS = frozenset(
    """a about above after again against all am an and any are as at be because been before being below
    between both but by can did do does doing don down during each few for from further had has have
    having he her here hers herself him himself his how i if in into is it its itself just me more most
    my myself no nor not now of off on once only or other our ours ourselves out over own s same she
    should so some such t than that the their theirs them themselves then there these they this those
    through to too under until up very was we were what when where which while who whom why will with
    you your yours yourself yourselves""".split()  # noqa: SIM905
)


def fold(text: str) -> str:
    """Strip accents: 'Sundström' -> 'Sundstrom'."""
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def tokenize(text: str) -> list[str]:
    words = [w for w in _TOKEN.findall(fold(text).lower()) if w not in STOPWORDS]
    return _stemmer.stemWords(words)
