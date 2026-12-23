"""Score a brief's findings against a task's answer key.

A key item is one expected finding: (measure, subject, jurisdiction) with either a set of companies or a count.
A finding is matched to the key item with the same (measure, subject, jurisdiction). Companies are scored by F1,
counts by exact match. A key item with no finding scores 0, and so does a finding that matches no key item. The
brief's score is the mean over key items plus unmatched findings.
"""

from __future__ import annotations

from .state import Finding


def f1(got: set, want: set) -> float:
    if not got and not want:
        return 1.0
    tp = len(got & want)
    return 0.0 if not tp else 2 * tp / (len(got) + len(want))


def score(findings: list[Finding], key: list[dict]) -> dict:
    by_key = {f.key(): f for f in findings}
    items = []
    for k in key:
        kk = (k["measure"], k.get("subject"), k.get("jurisdiction"))
        f = by_key.pop(kk, None)
        if f is None:
            s = 0.0
        elif k.get("count") is not None:
            s = float(f.count == k["count"])
        else:
            s = f1(set(f.companies), set(k["companies"]))
        items.append({"key": kk, "score": s, "found": f is not None})
    extra = [{"key": kk, "score": 0.0, "found": True, "extra": True} for kk in by_key]
    rows = items + extra
    return {"score": sum(r["score"] for r in rows) / len(rows) if rows else 1.0, "items": rows}
