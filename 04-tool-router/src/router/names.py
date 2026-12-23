"""Company-name normalisation, copied from project 03 (gold.company_key, text.fold, evaluate.name_matches) so
graph entities map onto the answer key's ids exactly as 03's ceiling maps them."""

from __future__ import annotations

import html
import re
import unicodedata

LEGAL_SUFFIX = re.compile(r"[,.]?\s+(inc|incorporated|corp|corporation|co|company|ltd|limited|llc|plc|n\.?v|"
                          r"b\.?v)\.?$", re.IGNORECASE)


def fold(text: str) -> str:
    """Strip accents: 'Sundström' -> 'Sundstrom'."""
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def company_key(name: str) -> str:
    """'ON SEMICONDUCTOR CORPORATION' and 'ON Semiconductor Corp' -> 'on semiconductor'."""
    k = html.unescape(name).lower().replace("&", " and ")
    k = re.sub(r"\s*/[a-z]{2}/?$", "", k)          # EDGAR state tags: 'QUALCOMM INC/DE'
    for _ in range(2):
        k = LEGAL_SUFFIX.sub("", k.strip())
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", k).split())


def _norm(s: str) -> str:
    s = fold(s).lower().replace("&", " and ")
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", s).split())


def _prefix(a: str, b: str, min_words: int) -> bool:
    wa, wb = a.split(), b.split()
    short, long_ = (wa, wb) if len(wa) <= len(wb) else (wb, wa)
    return len(short) >= min_words and long_[:len(short)] == short


def name_matches(pred: str, name: str, exact_only: bool = False) -> bool:
    p, g = _norm(company_key(pred)), _norm(company_key(name))
    return p == g or (not exact_only and _prefix(p, g, 2))
