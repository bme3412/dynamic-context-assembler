"""Grading: match predicted names to gold entities, then set precision / recall / F1.

Predictions are free text; gold people carry Form 4 names (LAST FIRST MIDDLE) and gold companies carry
EDGAR names. Matching is deterministic and deliberately conservative:

- person: every surname token must appear in the prediction, plus a given name or its initial
  ('Jen-Hsun Huang' = HUANG JEN HSUN, 'Lisa Su' = Su Lisa T). A surname one letter off is accepted when a
  given name matches too: Form 4 has 'Digirolomo' where the proxy has 'DiGirolamo'. Nicknames ('Bob' for Robert) fall back to the
  surname alone, but only when exactly one gold answer has that surname.
- company: same name once legal suffixes are dropped, the ticker, a known short name ('onsemi'), or one
  name being the start of the other ('Marvell' / 'Marvell Technology').
- subsidiary, organization: same name without suffixes, or one being the start of the other (2+ words). A gold
  entity may list aliases ('TSMC', 'TSM' for Taiwan Semiconductor Manufacturing Company Limited); any of them
  counts.

Each prediction can match one gold entity at most. Exact name matches are paired first, so 'ON Semiconductor
Japan Ltd' can't be taken by a prediction of 'ON Semiconductor Japan Holdings Ltd' when both are answers.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .gold import PARTICLES, SUFFIXES, company_key
from .text import fold

HONORIFICS = {"dr", "mr", "mrs", "ms", "prof", "sir"}
COMPANY_ALIASES = {"onsemi": "ON", "on semi": "ON", "amd": "AMD", "ti": "TXN", "adi": "ADI", "kla tencor": "KLAC",
                   "nxp": "NXPI", "macom": "MTSI", "lam": "LRCX", "amkor": "AMKR"}


def _norm(s: str) -> str:
    s = fold(s).lower().replace("&", " and ")
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", s).split())


def _person_tokens(text: str) -> list[str]:
    return [t for t in _norm(text.replace("-", " ")).split() if t not in HONORIFICS]


def split_form4_name(raw: str) -> tuple[list[str], list[str]]:
    """'HUANG JEN HSUN' -> (['huang'], ['jen', 'hsun']); 'DE GEUS AART' -> (['de', 'geus'], ['aart'])."""
    parts = raw.replace(",", " ").split()
    n = 1
    while n < len(parts) - 1 and parts[n - 1].upper() in PARTICLES:
        n += 1
    surname = _person_tokens(" ".join(parts[:n]))
    given = [t for t in _person_tokens(" ".join(parts[n:])) if t.upper() not in SUFFIXES and t not in ("jr", "sr")]
    return surname, given


def _one_edit(a: str, b: str) -> bool:
    """Same length and one letter different: 'digirolomo' / 'digirolamo' (Form 4 vs proxy spelling)."""
    return len(a) == len(b) >= 6 and sum(x != y for x, y in zip(a, b, strict=True)) == 1


def person_matches(pred: str, raw: str, allow_surname_only: bool = False) -> bool:
    p = set(_person_tokens(pred))
    surname, given = split_form4_name(raw)
    if not surname:
        return False
    # One misspelled surname letter is accepted only together with a matching given name.
    typo = len(surname) == 1 and any(_one_edit(surname[0], t) for t in p) and bool(p & set(given))
    if not set(surname) <= p and not typo:
        return False
    if p & set(given) or any(len(t) == 1 and g.startswith(t) for t in p for g in given):
        return True
    return allow_surname_only


def _prefix(a: str, b: str, min_words: int) -> bool:
    wa, wb = a.split(), b.split()
    short, long_ = (wa, wb) if len(wa) <= len(wb) else (wb, wa)
    return len(short) >= min_words and long_[:len(short)] == short


def company_matches(pred: str, name: str, ticker: str = "") -> bool:
    p, g = _norm(company_key(pred)), _norm(company_key(name))
    if p == g or (ticker and _norm(pred) == ticker.lower()):
        return True
    if COMPANY_ALIASES.get(_norm(pred)) == ticker:
        return True
    return _prefix(p, g, 1) and len(p.split()[0]) >= 3


def name_matches(pred: str, name: str, exact_only: bool = False) -> bool:
    p, g = _norm(company_key(pred)), _norm(company_key(name))
    return p == g or (not exact_only and _prefix(p, g, 2))


@dataclass
class Score:
    precision: float
    recall: float
    f1: float
    matched: list[tuple[str, str]] = field(default_factory=list)   # (prediction, gold name)
    false_positives: list[str] = field(default_factory=list)
    missed: list[str] = field(default_factory=list)


def score(question: dict, predictions: list[str], people: dict[str, str], companies: dict[str, dict]) -> Score:
    """people: owner CIK -> Form 4 raw name; companies: CIK -> {'name', 'ticker'}."""
    gold = question["answer"]
    kind = question["answer_kind"]
    surnames = {}
    if kind == "person":
        for g in gold:
            s = tuple(split_form4_name(people[g["id"].split(":", 1)[1]])[0])
            surnames[s] = surnames.get(s, 0) + 1

    def match(pred: str, g: dict, exact: bool) -> bool:
        key = g["id"].split(":", 1)[1]
        names = [g["name"], *g.get("aliases", [])]
        if kind == "organization":
            # 'NVIDIA CORP (NVDA)': graph search writes names with a ticker in brackets. Try the name without
            # it, and the bracketed part on its own (it is an alias such as a ticker).
            short = re.search(r"\(([^)]+)\)\s*$", pred)
            variants = [pred] + ([re.sub(r"\s*\([^)]*\)\s*$", "", pred), short.group(1)] if short else [])
            if len(variants) > 1:
                return any(match(v, g, exact) for v in variants[1:]) or _match_one(pred, names, exact)
        return _match_one(pred, names, exact) if kind not in ("person", "company") or exact else _match_kind(pred, g, key)

    def _match_one(pred: str, names: list[str], exact: bool) -> bool:
        if exact:
            return any(_norm(company_key(pred)) == _norm(company_key(n)) for n in names)
        return any(name_matches(pred, n) for n in names)

    def _match_kind(pred: str, g: dict, key: str) -> bool:
        if kind == "person":
            raw = people[key]
            unique = surnames[tuple(split_form4_name(raw)[0])] == 1
            return person_matches(pred, raw, allow_surname_only=unique)
        if kind == "company":
            c = companies[key]
            return company_matches(pred, c["name"], c["ticker"]) or company_matches(pred, g["name"], c["ticker"])
        return False

    seen_preds = list(dict.fromkeys(p.strip() for p in predictions if p.strip()))
    unmatched_gold, unmatched_preds = list(gold), list(seen_preds)
    matched = []
    for exact in (True, False):
        for pred in list(unmatched_preds):
            hit = next((g for g in unmatched_gold if match(pred, g, exact)), None)
            if hit:
                unmatched_gold.remove(hit)
                unmatched_preds.remove(pred)
                matched.append((pred, hit["name"]))
    matched.sort(key=lambda m: seen_preds.index(m[0]))
    fps = unmatched_preds
    tp = len(matched)
    precision = tp / len(seen_preds) if seen_preds else 0.0
    recall = tp / len(gold) if gold else 0.0
    f1 = 2 * precision * recall / (precision + recall) if tp else 0.0
    return Score(precision, recall, f1, matched, fps, [g["name"] for g in unmatched_gold])
