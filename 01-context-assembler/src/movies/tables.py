"""The underlying data as plain tables, for the Data view."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

from .data import store
from .pipeline import _curated, candidates

Row = dict[str, Any]


def _questions() -> list[Row]:
    return [{"q": i, "v": [q["id"], q["cragType"], q["kind"], q["q"], q["cragAnswer"], q["queryTime"],
                           q["n"], len(q["docs"])]} for i, q in enumerate(store().questions)]


def _question_documents() -> list[Row]:
    rows = []
    for i, q in enumerate(store().questions):
        for item in candidates(_curated(i), "page"):
            m = item.meta
            rows.append({"q": i, "v": [q["id"], m["di"] + 1, m["key"], m["site"], m["dup"],
                                       store().docs[m["key"]]["n"], round(item.score, 3)]})
    return rows


def _documents() -> list[Row]:
    return [{"key": k, "v": [k, d["site"], d["title"], d["url"], d["htmlTokens"], d["n"],
                             round(d["n"] / d["htmlTokens"], 4) if d["htmlTokens"] else None,
                             len(d["p"]), d["snippet"] or None]} for k, d in store().docs.items()]


def _passages() -> list[Row]:
    return [{"key": k, "v": [k, i + 1, p[1], len(p[0]), p[0]]}
            for k, d in store().docs.items() for i, p in enumerate(d["p"])]


def _awards() -> list[Row]:
    return [{"v": [None if x == "" else x for x in row]} for row in store().awards]


def _tools() -> list[Row]:
    return [{"v": [t["name"], t["n"], t["schema"]["description"], json.dumps(t["schema"]["parameters"])]}
            for t in store().tools]


def _tool_calls() -> list[Row]:
    return [{"q": i, "v": [q["id"], c["tool"], json.dumps(c["args"]), c["n"], json.dumps(c["result"])]}
            for i, q in enumerate(store().questions) for c in q["calls"]]


TABLES: dict[str, dict[str, Any]] = {
    "questions": {"note": "One row per CRAG question loaded here.", "scoped": True, "rows": _questions,
                  "cols": ["interaction_id", "question_type", "kind", "query", "answer", "query_time",
                           "query_tokens", "n_results"]},
    "question_documents": {"note": "The five search results stored with each question, in rank order. "
                                   "bm25 is the page score against the question.",
                           "scoped": True, "rows": _question_documents,
                           "cols": ["interaction_id", "rank", "doc_id", "site", "duplicate", "text_tokens", "bm25"]},
    "documents": {"note": "One row per unique page. html_tokens is the archived HTML; text_tokens is what "
                          "survives cleaning.", "scoped": True, "rows": _documents,
                  "cols": ["doc_id", "site", "title", "url", "html_tokens", "text_tokens", "kept_ratio",
                           "passages", "snippet"]},
    "passages": {"note": "Pages split into passages of about 220 tokens. This is the text the strategies "
                         "choose from.", "scoped": True, "rows": _passages,
                 "cols": ["doc_id", "passage", "tokens", "chars", "text"]},
    "awards": {"note": "The full Oscar table the lookup tools query. year is the ceremony year.",
               "scoped": False, "rows": _awards, "cols": ["year", "category", "winners", "nominees"]},
    "tools": {"note": "The function schemas offered to the model, with their token cost.", "scoped": False,
              "rows": _tools, "cols": ["name", "schema_tokens", "description", "parameters"]},
    "tool_calls": {"note": "What each lookup returns for each question, computed from the awards table.",
                   "scoped": True, "rows": _tool_calls,
                   "cols": ["interaction_id", "tool", "args", "result_tokens", "result"]},
}

_cache: dict[str, list[Row]] = {}


def _rows(name: str) -> list[Row]:
    if name not in _cache:
        fn: Callable[[], list[Row]] = TABLES[name]["rows"]
        _cache[name] = fn()
    return _cache[name]


def _dtype(values: list[Any]) -> str:
    present = [v for v in values if v is not None]
    if not present:
        return "object"
    if all(isinstance(v, bool) for v in present):
        return "bool"
    if all(isinstance(v, int) and not isinstance(v, bool) for v in present):
        return "int64"
    if all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in present):
        return "float64"
    return "object"


def index() -> list[dict]:
    return [{"name": name, "rows": len(_rows(name)), "scoped": t["scoped"], "note": t["note"]}
            for name, t in TABLES.items()]


def table(name: str, question: int | None = None) -> dict:
    spec, rows = TABLES[name], _rows(name)
    indexed = list(enumerate(rows))
    if question is not None and spec["scoped"]:
        keys = set(store().questions[question]["docs"])
        indexed = [(i, r) for i, r in indexed if r.get("q") == question or r.get("key") in keys]
    return {"name": name, "note": spec["note"], "scoped": spec["scoped"], "cols": spec["cols"],
            "dtypes": [_dtype([r["v"][c] for r in rows]) for c in range(len(spec["cols"]))],
            "total": len(rows), "index": [i for i, _ in indexed], "rows": [r["v"] for _, r in indexed]}
