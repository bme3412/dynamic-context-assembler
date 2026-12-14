"""The lookup tools: working implementations over the Oscar table and the archived pages."""

from __future__ import annotations

import json
import re
from typing import Any

from .data import store

_ALIASES = {
    "actor": "actor in a leading role",
    "lead actor": "actor in a leading role",
    "actress": "actress in a leading role",
    "lead actress": "actress in a leading role",
    "supporting actor": "actor in a supporting role",
    "supporting actress": "actress in a supporting role",
    "picture": "best picture",
    "director": "directing",
    "directing": "directing",
    "animated feature": "animated feature film",
    "animated film": "animated feature film",
    "documentary feature": "documentary (feature)",
    "documentary": "documentary (feature)",
    "original song": "music (original song)",
    "original score": "music (original score)",
    "international feature": "international feature film",
    "foreign language film": "foreign language film",
    "adapted screenplay": "writing (adapted screenplay)",
    "original screenplay": "writing (original screenplay)",
}


def _norm(category: str) -> str:
    text = re.sub(r"\s+", " ", category.strip().lower())
    text = re.sub(r"^(the )?(academy award|oscar) for ", "", text)
    stripped = re.sub(r"^best ", "", text)
    return _ALIASES.get(stripped, _ALIASES.get(text, text))


def _match_category(category: str, available: list[str]) -> str | None:
    """Map what the model asked for onto a category name that exists that year."""
    wanted = _norm(category)
    lowered = {name.lower(): name for name in available}
    for candidate in (wanted, "best " + wanted, re.sub(r"^best ", "", wanted)):
        if candidate in lowered:
            return lowered[candidate]
    partial = [name for low, name in lowered.items() if wanted in low or low in wanted]
    return partial[0] if len(partial) == 1 else None


def _year_rows(year: int) -> list[list]:
    return [row for row in store().awards if row[0] == year]


def _film_pattern(film: str) -> re.Pattern:
    f = re.escape(film.strip())
    return re.compile(rf'(?:- {f}(?=, |$))|(?:(?:from|in) {f};)', re.IGNORECASE)


def get_award_winner(year: int, category: str) -> dict:
    rows = _year_rows(int(year))
    if not rows:
        return {"error": f"No ceremony recorded for {year}."}
    name = _match_category(category, [r[1] for r in rows])
    if not name:
        return {"error": f"No category matching '{category}' in {year}.",
                "categories": sorted(r[1] for r in rows)}
    row = next(r for r in rows if r[1] == name)
    return {"year": int(year), "category": name, "winner": row[2]}


def get_nominees(year: int, category: str) -> dict:
    rows = _year_rows(int(year))
    if not rows:
        return {"error": f"No ceremony recorded for {year}."}
    name = _match_category(category, [r[1] for r in rows])
    if not name:
        return {"error": f"No category matching '{category}' in {year}.",
                "categories": sorted(r[1] for r in rows)}
    row = next(r for r in rows if r[1] == name)
    return {"year": int(year), "category": name, "winner": row[2], "other_nominees": row[3]}


def get_film_awards(film: str) -> dict:
    pattern = _film_pattern(film)
    by_year: dict[int, dict] = {}
    for year, category, winners, nominees in store().awards:
        won = bool(pattern.search(winners))
        if not (won or pattern.search(nominees)):
            continue
        entry = by_year.setdefault(year, {"won": [], "nominated_only": []})
        entry["won" if won else "nominated_only"].append(category)
    # Counts stay per ceremony: two different films can share a title (Titanic, 1954 and 1998).
    ceremonies = [
        {"year": year, "wins": len(c["won"]), "nominations": len(c["won"]) + len(c["nominated_only"]),
         "won": c["won"], "nominated_only": c["nominated_only"]}
        for year, c in sorted(by_year.items())
    ]
    return {"film": film, "ceremonies": ceremonies}


def get_category_history(category: str) -> dict:
    names = sorted({row[1] for row in store().awards})
    name = _match_category(category, names)
    if not name:
        return {"error": f"No category matching '{category}'.", "categories": names}
    return {"category": name,
            "winners": [{"year": r[0], "winner": r[2]} for r in store().awards if r[1] == name]}


def search_documents(query: str, limit: int = 3) -> dict:
    s = store()
    results = []
    for key, score in s.passages.search(query, max(1, min(int(limit), 8))):
        doc_key, index = key.rsplit(":", 1)
        text, _ = s.passage(doc_key, int(index))
        results.append({"source": s.docs[doc_key]["url"], "score": round(score, 2), "passage": text})
    return {"query": query, "results": results}


_REGISTRY = {
    "get_award_winner": get_award_winner,
    "get_nominees": get_nominees,
    "get_film_awards": get_film_awards,
    "get_category_history": get_category_history,
    "search_documents": search_documents,
}


def run(name: str, arguments: dict[str, Any]) -> dict:
    """Execute a tool call. Bad names and bad arguments come back as data, not exceptions."""
    fn = _REGISTRY.get(name)
    if fn is None:
        return {"error": f"Unknown tool '{name}'."}
    try:
        return fn(**arguments)
    except (TypeError, ValueError) as exc:
        return {"error": f"Bad arguments for {name}: {exc}"}


def dumps(result: dict) -> str:
    return json.dumps(result, ensure_ascii=False, separators=(",", ":"))
