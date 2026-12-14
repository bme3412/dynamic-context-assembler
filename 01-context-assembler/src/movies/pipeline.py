"""Turns a question and a set of controls into an assembled request, and checks the result."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any, Literal

from pydantic import BaseModel, Field

from context_assembler import Assembly, Item, Stage, assemble, count_tokens, tokenize
from context_assembler.strategies import STRATEGIES, STRATEGY_IDS

from .data import store

BUDGETS = [512, 768, 1024, 1536, 2048, 3072, 4096, 6144, 8192, 12288, 16384]

ROUTES = [
    (re.compile(r"\b(19|20)\d\d\b.*\b(won|win|took home|received|earned)\b|"
                r"\b(won|win|took home|received|earned)\b.*\b(19|20)\d\d\b", re.IGNORECASE),
     ["get_award_winner"], "names a ceremony year and asks who won"),
    (re.compile(r"\bat the time\b|\bwhen .* won\b", re.IGNORECASE),
     ["get_award_winner"], "needs a winner from a year found along the way"),
    (re.compile(r"nominated", re.IGNORECASE), ["get_nominees", "get_film_awards"], "asks about nominations"),
    (re.compile(r"how many|higher number|most oscars|most academy", re.IGNORECASE),
     ["get_film_awards"], "counts awards for a film"),
    (re.compile(r"which .*category|what year did", re.IGNORECASE),
     ["get_film_awards"], "asks about one film's award record"),
]


class Settings(BaseModel):
    budget: int = Field(4096, ge=64, le=200_000)
    reserve: int = Field(512, ge=16, le=16_384)
    strategy: Literal["order", "bm25", "density", "knap"] = "bm25"
    unit: Literal["page", "passage"] = "page"
    tools: Literal["all", "routed", "none"] = "all"
    dedupe: bool = False
    style: bool = True
    off: set[str] = Field(default_factory=set)
    pin: set[str] = Field(default_factory=set)


class QuestionRef(BaseModel):
    index: int | None = None
    text: str | None = None


@dataclass
class Question:
    index: int | None
    text: str
    n: int
    kind: str
    docs: list[str]
    reference: str | None = None
    crag_type: str | None = None
    crag_answer: str | None = None
    query_time: str | None = None
    crag_id: str | None = None
    facts: list[dict] = field(default_factory=list)
    distractors: list[dict] = field(default_factory=list)
    calls: list[dict] = field(default_factory=list)

    @property
    def terms(self) -> list[str]:
        return list(dict.fromkeys(tokenize(self.text)))

    @property
    def curated(self) -> bool:
        return self.index is not None


def _curated(index: int) -> Question:
    q = store().questions[index]
    return Question(index=index, text=q["q"], n=q["n"], kind=q["kind"], docs=q["docs"],
                    reference=q["reference"], crag_type=q["cragType"], crag_answer=q["cragAnswer"],
                    query_time=q["queryTime"], crag_id=q["id"], facts=q["facts"],
                    distractors=q["distractors"], calls=q["calls"])


@lru_cache(maxsize=256)
def _custom(text: str) -> Question:
    # A new question has no stored search results, so retrieve pages from the whole corpus.
    keys = [key for key, _ in store().pages.search(text, 5)]
    return Question(index=None, text=text, n=count_tokens(text), kind="Your question", docs=keys)


def resolve(ref: QuestionRef) -> Question:
    s = store()
    if ref.index is not None:
        if not 0 <= ref.index < len(s.questions):
            raise ValueError("No such question.")
        return _curated(ref.index)
    text = (ref.text or "").strip()
    if not text:
        raise ValueError("Ask a question.")
    for i, q in enumerate(s.questions):
        if q["q"].lower().rstrip("?") == text.lower().rstrip("?"):
            return _curated(i)
    return _custom(text[:400])


def route(question: str) -> dict[str, str]:
    picked: dict[str, str] = {}
    for pattern, names, why in ROUTES:
        if pattern.search(question):
            for name in names:
                picked.setdefault(name, why)
    return picked or {"search_documents": "no rule matched, so fall back to search"}


_candidate_cache: dict[tuple, list[Item]] = {}

# Each source is sent as "[n] url" above its text. That label costs tokens too, so it is charged
# to the item. Set to False to count text only (used to compare against the static prototype).
FRAMING = True
SOURCES_LABEL = "\n\nSources:\n\n"


def _label_cost(url: str) -> int:
    return count_tokens(f"[99] {url}\n") + 2 if FRAMING else 0


def candidates(question: Question, unit: str) -> list[Item]:
    """Every document unit that could go in the request, in search order, scored with BM25."""
    cache_key = (question.index, question.text, unit, FRAMING)
    if cache_key in _candidate_cache:
        return _candidate_cache[cache_key]
    s, terms, seen, out = store(), question.terms, set(), []
    for di, key in enumerate(question.docs):
        doc = s.docs[key]
        dup = key in seen
        seen.add(key)
        label = _label_cost(doc["url"])
        base = {"di": di, "key": key, "title": doc["title"], "site": doc["site"], "dup": dup, "label": label}
        if unit == "page" or not doc["p"]:
            score = s.pages.score(terms, key) if doc["n"] else 0.0
            out.append(Item(id=f"d{di}", cat="doc", name=doc["title"], sub=doc["site"],
                            n=doc["n"] + label if doc["n"] else 0,
                            score=score, meta={**base, "pi": -1, "empty": not doc["n"]}))
        else:
            for pi, (_, n, _tok) in enumerate(doc["p"]):
                out.append(Item(id=f"d{di}p{pi}", cat="doc", name=doc["title"],
                                sub=f"{doc['site']} · passage {pi + 1}", n=n + label,
                                score=s.passages.score(terms, f"{key}:{pi}"),
                                meta={**base, "pi": pi, "empty": False}))
    _candidate_cache[cache_key] = out
    return out


def unit_text(item_meta: dict) -> str:
    s = store()
    if item_meta["pi"] >= 0:
        return s.passage(item_meta["key"], item_meta["pi"])[0]
    return s.page_text(item_meta["key"])


def build(question: Question, settings: Settings) -> Assembly:
    s = store().raw
    required = [
        Item(id="p0", cat="prompt", name="Core instructions", sub="Required", n=s["systemN"],
             meta={"text": s["system"]}),
        Item(id="p1", cat="prompt", name="User question", sub="Required",
             n=question.n + (count_tokens(SOURCES_LABEL) + 2 if FRAMING else 0),
             meta={"text": question.text}),
        Item(id="p3", cat="reply", name="Reply reservation", sub="Required", n=settings.reserve,
             meta={"text": "Space set aside for the model's answer before any input is chosen."}),
    ]
    style = Stage(kept_reason="Included", items=[Item(
        id="p2", cat="prompt", name="Style instructions", sub="Optional", n=s["styleN"],
        blocked="Switched off" if not settings.style else "Excluded" if "p2" in settings.off else "",
        meta={"text": s["style"]})])

    routed = route(question.text)
    tools = Stage(kept_reason="Included", items=[Item(
        id=t["id"], cat="tool", name=t["name"], sub="Function schema", n=t["n"],
        blocked=("Tools off" if settings.tools == "none" else "Excluded" if t["id"] in settings.off
                 else "Not routed" if settings.tools == "routed" and t["name"] not in routed else ""),
        meta={"schema": t["schema"], "why": routed.get(t["name"], "")}) for t in s["tools"]])

    docs = []
    for item in candidates(question, settings.unit):
        blocked = ("Excluded" if item.id in settings.off else "Empty page" if item.meta["empty"]
                   else "Duplicate" if settings.dedupe and item.meta["dup"] else "")
        docs.append(item.model_copy(update={"blocked": blocked}))
    documents = Stage(items=docs, strategy=settings.strategy, pinned=settings.pin)

    # Taken naively, optional instructions go in first. Otherwise they are the lowest priority.
    stages = [style, tools, documents] if settings.strategy == "order" else [tools, documents, style]
    return assemble(settings.budget, required, stages)


# --------------------------------------------------------------------------- evidence check

def _compiled(spec: dict) -> re.Pattern | None:
    return re.compile(spec["re"], re.IGNORECASE) if spec.get("re") else None


def _hit(decision, pattern: re.Pattern) -> dict | None:
    text = unit_text(decision.meta)
    match = pattern.search(text)
    if not match:
        return None
    a, b = max(0, match.start() - 150), min(len(text), match.end() + 150)
    return {"id": decision.id, "di": decision.meta["di"], "pi": decision.meta["pi"],
            "title": decision.meta["title"], "site": decision.meta["site"],
            "excerpt": ("…" if a else "") + text[a:b] + ("…" if b < len(text) else "")}


def evaluate(question: Question, assembly: Assembly) -> dict | None:
    """Does the selected context contain what the reference answer needs? None if there is no reference."""
    if not question.curated:
        return None
    docs = [d for d in assembly.decisions if d.cat == "doc"]
    kept = [d for d in docs if d.keep]
    kept_tools = {d.name for d in assembly.decisions if d.cat == "tool" and d.keep}
    facts = []
    for spec in question.facts:
        pattern = _compiled(spec)
        hit = next((h for h in (_hit(d, pattern) for d in kept) if h), None) if pattern else None
        available = bool(pattern) and any(pattern.search(unit_text(d.meta)) for d in docs if d.n)
        how = "docs" if hit else "tool" if spec.get("tool") in kept_tools else "none"
        facts.append({"label": spec["label"], "tool": spec.get("tool"), "re": spec.get("re"),
                      "hit": hit, "available": available, "how": how})
    risks = []
    for spec in question.distractors:
        hit = next((h for h in (_hit(d, _compiled(spec)) for d in kept) if h), None)
        if hit:
            risks.append({"label": spec["label"], "answer": spec["answer"], "re": spec["re"], "hit": hit})
    findable = [f for f in facts if f["available"]]
    recall = sum(f["how"] == "docs" for f in findable) / len(findable) if findable else None
    if assembly.failed:
        verdict = "fail"
    elif all(f["how"] == "docs" for f in facts):
        verdict = "docs"
    elif all(f["how"] != "none" for f in facts):
        verdict = "tool"
    else:
        verdict = "none"
    needed = {f["tool"] for f in facts if f["how"] == "tool"}
    calls = [c for c in question.calls if c["tool"] in kept_tools and c["tool"] in needed]
    call_tokens = sum(c["n"] for c in calls)
    return {"verdict": verdict, "facts": facts, "risks": risks, "recall": recall, "calls": calls,
            "callTokens": call_tokens, "callsFit": call_tokens <= assembly.free}


def lesson(question: Question, settings: Settings, assembly: Assembly, ev: dict | None) -> str:
    """One sentence on what this selection shows, derived from the result."""
    docs = [d for d in assembly.decisions if d.cat == "doc"]
    kept = [d for d in docs if d.keep]
    unit = "pages" if settings.unit == "page" else "passages"
    strategy = next(s for s in STRATEGIES if s["id"] == settings.strategy)
    summary = f"{strategy['desc']} It kept {len(kept)} of {len(docs)} {unit} and left {assembly.free:,} tokens free."
    if assembly.failed:
        return (f"Required content alone is {assembly.required_total:,} tokens. Nothing optional was "
                "considered. Raise the budget or shrink the reply reservation.")
    if ev is None:
        return summary
    risks, facts = ev["risks"], ev["facts"]
    if ev["verdict"] == "none" and risks:
        return (f"The context holds text that points at \"{risks[0]['answer']}\" and nothing that confirms "
                "the reference answer. This is how a confident wrong answer gets built.")
    absent = next((f for f in facts if f["how"] == "none" and not f["available"]), None)
    if absent:
        return (f"No retrieved page states \"{absent['label']}\". A bigger budget cannot help, because the "
                "fact is not in the pages. Only a lookup tool can supply it.")
    dup_tokens = sum(d.n for d in kept if d.meta["dup"])
    if dup_tokens:
        return (f"{dup_tokens:,} tokens are spent on pages the search returned more than once. "
                "Turn on \"Drop duplicate pages\" to get them back.")
    cap = settings.budget - sum(assembly.tokens(c) for c in ("prompt", "tool", "reply"))
    lost = next((f for f in facts if f["available"] and f["how"] != "docs"), None)
    big = max((d for d in docs if not d.keep and d.reason == "Over budget" and d.n > cap),
              key=lambda d: d.n, default=None)
    if lost and settings.unit == "page" and big:
        return (f"\"{big.name[:48]}\" is {big.n:,} tokens, more than the {max(cap, 0):,} left for documents. "
                "A page that size can never fit whole. Switch the unit to passages.")
    if lost:
        return (f"A page that states \"{lost['label']}\" exists but was not selected. "
                "Try another strategy or a larger budget.")
    if risks:
        return (f"The answer is supported, but the context also carries text pointing at "
                f"\"{risks[0]['answer']}\". More context is not always safer.")
    if ev["verdict"] == "tool" and any(not f["re"] for f in facts):
        return ("No retrieved page states every fact this question needs. Only the lookup tool can supply "
                f"the rest, so the tool schema is worth its {assembly.tokens('tool'):,} tokens here.")
    return summary


def compare(question: Question, settings: Settings) -> list[dict]:
    rows = []
    for strategy in STRATEGIES:
        a = build(question, settings.model_copy(update={"strategy": strategy["id"]}))
        ev = evaluate(question, a)
        docs = [d for d in a.decisions if d.cat == "doc"]
        rows.append({"id": strategy["id"], "name": strategy["name"], "docTokens": a.tokens("doc"),
                     "kept": sum(d.keep for d in docs), "total": len(docs),
                     "recall": ev["recall"] if ev else None, "verdict": ev["verdict"] if ev else None,
                     "risk": bool(ev and ev["risks"])})
    return rows


def sweep(settings: Settings) -> dict[str, Any]:
    """Evidence recall for every strategy at every budget, averaged over the curated questions."""
    questions = [_curated(i) for i in range(len(store().questions))]
    clean = settings.model_copy(update={"off": set(), "pin": set()})
    series = []
    for strategy in STRATEGIES:
        points = []
        for budget in BUDGETS:
            recalls, answerable = [], 0
            for q in questions:
                ev = evaluate(q, build(q, clean.model_copy(update={"strategy": strategy["id"], "budget": budget})))
                if ev["recall"] is not None:
                    recalls.append(ev["recall"])
                answerable += ev["verdict"] in ("docs", "tool")
            points.append({"budget": budget, "recall": sum(recalls) / len(recalls) if recalls else 0.0,
                           "answerable": answerable / len(questions)})
        series.append({"id": strategy["id"], "name": strategy["name"], "points": points})
    scored = sum(any(f.get("re") and any(re.search(f["re"], store().page_text(k), re.IGNORECASE) for k in q.docs)
                     for f in q.facts) for q in questions)
    return {"budgets": BUDGETS, "series": series, "scored": scored, "questions": len(questions)}


# --------------------------------------------------------------------------- the request itself

def messages(question: Question, assembly: Assembly, shorten: bool = False) -> dict[str, Any]:
    """The request a model receives for this selection, plus a recount of what it really costs."""
    kept = assembly.by_id()
    system = "\n\n".join(kept[i].meta["text"] for i in ("p0", "p2") if i in kept and kept[i].keep)
    sources, shown = [], []
    for number, d in enumerate(assembly.kept("doc"), start=1):
        text = unit_text(d.meta)
        head = f"[{number}] {store().docs[d.meta['key']]['url']}"
        sources.append(f"{head}\n{text}")
        shown.append(f"{head}\n{text[:240]}… [{d.n:,} tokens, shortened for display]"
                     if shorten and len(text) > 260 else f"{head}\n{text}")
    def user(parts: list[str]) -> str:
        return question.text + (SOURCES_LABEL + "\n\n".join(parts) if parts else "")
    tools = [{"type": "function", "function": d.meta["schema"]} for d in assembly.kept("tool")]
    recount = (count_tokens(system) + count_tokens(user(sources))
               + sum(d.n for d in assembly.kept("tool")))
    counted = assembly.used - assembly.tokens("reply")
    return {
        "system": system, "user": user(sources), "user_display": user(shown), "tools": tools,
        "counted": counted, "recount": recount, "overhead": recount - counted,
        "fits": (not assembly.failed) and recount + assembly.tokens("reply") <= assembly.budget,
    }


__all__ = ["BUDGETS", "STRATEGY_IDS", "Question", "QuestionRef", "Settings", "build", "candidates",
           "compare", "evaluate", "lesson", "messages", "resolve", "route", "sweep", "unit_text"]
