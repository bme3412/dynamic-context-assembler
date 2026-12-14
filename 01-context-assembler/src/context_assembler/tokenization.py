"""Token counting. One encoding for now; the function is the seam for per-model tokenizers."""

from __future__ import annotations

from functools import lru_cache
from itertools import pairwise

import tiktoken


@lru_cache(maxsize=4)
def _encoding(name: str) -> tiktoken.Encoding:
    return tiktoken.get_encoding(name)


def count_tokens(text: str, encoding: str = "o200k_base") -> int:
    return len(_encoding(encoding).encode(text, disallowed_special=()))


def token_pieces(text: str, encoding: str = "o200k_base") -> list[str]:
    """The text cut at its token boundaries, one string per token."""
    enc = _encoding(encoding)
    tokens = enc.encode(text, disallowed_special=())
    _, offsets = enc.decode_with_offsets(tokens)
    bounds = [*offsets, len(text)]
    return [text[a:b] for a, b in pairwise(bounds)]
