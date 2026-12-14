"""Figures for the "How it works" page, computed from the dataset so the writeup cannot drift from it."""

from __future__ import annotations

import re
import statistics

from context_assembler.strategies import STRATEGIES
from context_assembler.tokenization import token_pieces

from .data import store
from .pipeline import Settings, _curated, build, candidates, evaluate, sweep, unit_text

TENET, OLDMAN, TERMINATOR = 0, 4, 6


def _sentence(text: str) -> str:
    """A readable sentence from the page that names the film and the award."""
    for line in text.split("\n"):
        for sentence in re.split(r"(?<=[.!?])\s+", line):
            if 90 <= len(sentence) <= 230 and "Tenet" in sentence and "Oscar" in sentence:
                return sentence
    return text[:180]


def _segments(assembly) -> list[dict]:
    order = ["reply", "prompt", "tool", "doc"]
    kept = sorted(assembly.kept(), key=lambda d: order.index(d.cat))
    return [{"cat": d.cat, "n": d.n, "name": d.name} for d in kept]


def explainer() -> dict:
    s = store()
    default = Settings()
    questions = [_curated(i) for i in range(len(s.questions))]

    # 1. How much the search returns, per question, against the window.
    found = [{"index": q.index, "q": q.text, "tokens": sum(c.n for c in candidates(q, "page"))} for q in questions]

    # 2. One real sentence, cut into tokens.
    tenet = questions[TENET]
    tenet_page = next(k for k in tenet.docs if "Tenet" in s.docs[k]["title"])
    sentence = _sentence(s.page_text(tenet_page))
    pieces = token_pieces(sentence)

    # 3. HTML to text.
    page = s.docs[tenet_page]
    docs = list(s.docs.values())
    cleaning = {
        "page": {"title": page["title"], "site": page["site"], "html": page["htmlTokens"], "text": page["n"],
                 "passages": len(page["p"])},
        "all": {"pages": len(docs), "html": sum(d["htmlTokens"] for d in docs), "text": sum(d["n"] for d in docs),
                "empty": sum(not d["n"] for d in docs)},
    }

    # 4. What shares the window, for the default request.
    a = build(tenet, default)
    fixed = sum(d.n for d in a.decisions if d.fixed and d.cat == "prompt")
    anatomy = {"budget": a.budget, "reply": a.tokens("reply"), "fixed": fixed, "tools": a.tokens("tool"),
               "room": a.budget - a.tokens("reply") - fixed - a.tokens("tool"), "docs": a.tokens("doc"),
               "free": a.free, "segments": _segments(a)}

    # 5. Match scores for the five pages.
    wrong = [re.compile(d["re"], re.IGNORECASE) for d in tenet.distractors]
    by_id = a.by_id()
    scores = [{"title": c.name, "site": c.meta["site"], "score": round(c.score, 1), "n": c.n,
               "keep": by_id[c.id].keep, "snippet": unit_text(c.meta)[:170],
               "misleading": any(rx.search(c.name) for rx in wrong)}
              for c in sorted(candidates(tenet, "page"), key=lambda c: -c.score)]

    # 6. The four methods on one question where they differ.
    terminator = questions[TERMINATOR]
    wide = Settings(budget=8192)
    methods = []
    for strategy in STRATEGIES:
        built = build(terminator, wide.model_copy(update={"strategy": strategy["id"]}))
        pages = [d for d in built.decisions if d.cat == "doc"]
        methods.append({"id": strategy["id"], "name": strategy["name"], "desc": strategy["desc"],
                        "docTokens": built.tokens("doc"),
                        "docs": [{"title": d.name, "site": d.meta["site"], "n": d.n, "keep": d.keep,
                                  "dup": d.meta["dup"], "reason": d.reason} for d in pages]})
    fixed_t = sum(d.n for d in built.decisions if d.fixed and d.cat == "prompt")
    methods_room = wide.budget - built.tokens("reply") - fixed_t - built.tokens("tool")

    # 7. One large page, whole and in passages.
    big_key = max(tenet.docs, key=lambda k: s.docs[k]["n"])
    di = tenet.docs.index(big_key)
    whole = by_id[f"d{di}"]
    in_passages = build(tenet, default.model_copy(update={"unit": "passage"}))
    parts = [d for d in in_passages.decisions if d.cat == "doc" and d.meta["di"] == di]
    parts.sort(key=lambda d: d.meta["pi"])
    all_passages = [p[1] for d in docs for p in d["p"]]
    passages = {"title": s.docs[big_key]["title"], "site": s.docs[big_key]["site"], "whole": whole.n,
                "wholeKept": whole.keep, "room": anatomy["room"],
                "parts": [{"n": d.n, "keep": d.keep, "score": round(d.score, 1)} for d in parts],
                "total": len(all_passages), "median": int(statistics.median(all_passages))}

    # 8. Questions the pages cannot answer, and one tool call.
    generous = Settings(budget=16384)
    evaluations = [evaluate(q, build(q, generous)) for q in questions]
    oldman = questions[OLDMAN]
    oldman_ev = evaluate(oldman, build(oldman, default))
    first = build(oldman, default)
    call = oldman.calls[0]
    tools = {"question": oldman.text, "reference": oldman.reference,
             "noPageAnswers": sum(not any(f["available"] for f in ev["facts"]) for ev in evaluations),
             "needsTool": sum(any(not f["available"] for f in ev["facts"]) for ev in evaluations),
             "questions": len(questions), "schemaTokens": sum(t["n"] for t in s.tools),
             "facts": [{"label": f["label"], "how": f["how"]} for f in oldman_ev["facts"]],
             "request1": first.used - first.tokens("reply"), "call": call}

    # 9. Does the method matter, and the page that misleads.
    results = [c for q in questions for c in candidates(q, "page")]
    misled = evaluate(terminator, build(terminator, default.model_copy(update={"tools": "none"})))
    risk = misled["risks"][0]
    outcome = {"sweep": sweep(Settings(unit="passage")), "results": len(results),
               "duplicates": sum(c.meta["dup"] for c in results), "empty": sum(c.meta["empty"] for c in results),
               "misleading": {"question": terminator.text, "reference": terminator.reference,
                              "answer": risk["answer"], "excerpt": risk["hit"]["excerpt"],
                              "title": risk["hit"]["title"], "re": risk["re"]}}

    return {
        "window": {"budget": default.budget, "found": found, "question": tenet.text},
        "token": {"sentence": sentence, "pieces": pieces, "words": len(sentence.split()), "site": page["site"]},
        "cleaning": cleaning, "anatomy": anatomy,
        "scores": {"question": tenet.text, "terms": tenet.terms, "pages": scores},
        "methods": {"question": terminator.text, "budget": wide.budget, "room": methods_room, "methods": methods},
        "passages": passages, "tools": tools, "outcome": outcome,
    }
