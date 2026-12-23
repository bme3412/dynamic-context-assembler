"""Matching the copied labels to this project's passages.

The labels were written against project 03's text. Their quotes are verbatim except for two marks: "..." where
the labeller cut words, and " | " between table cells. Subsidiary names were parsed from Exhibit 21 tables, which
dropped some bracketed parts ("Intel Israel (74) Limited" is labelled "Intel Israel Limited") and kept footnote
digits ("Core Systems LLC 1").
"""

from __future__ import annotations

import re

from .text import norm

CUT = re.compile(r"\s*(?:\.\.\.|…|\s\|\s)\s*")
BRACKETS = re.compile(r"\s*\([^)]*\)\s*")


def segments(quote: str) -> list[str]:
    return [s for s in (x.strip(" ,;:") for x in CUT.split(norm(quote))) if s]


def quote_in(text: str, quote: str) -> bool:
    """Every segment of the quote appears in the text, in order."""
    t, pos = norm(text), 0
    for seg in segments(quote):
        i = t.find(seg, pos)
        if i < 0:
            return False
        pos = i + len(seg)
    return True


def name_key(name: str) -> str:
    n = BRACKETS.sub(" ", norm(name))
    return re.sub(r"\s+\d+$", "", " ".join(n.split()))


def name_in(text: str, name: str) -> bool:
    return name_key(name) in " ".join(BRACKETS.sub(" ", norm(text)).split())
