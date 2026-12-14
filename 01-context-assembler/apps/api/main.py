"""HTTP API for the Cutaway front end.

Run from the project folder:
    uv run uvicorn apps.api.main:app --reload --port 8000
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

# On a host that runs this file without installing the project, make src/ importable.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from context_assembler.strategies import STRATEGIES
from movies import llm, tables
from movies.data import DATASET, store
from movies.explainer import explainer
from movies.pipeline import (
    BUDGETS,
    QuestionRef,
    Settings,
    build,
    compare,
    evaluate,
    lesson,
    messages,
    resolve,
    sweep,
)

# The key can live in this project's .env or in the projects/ folder above it.
_HERE = Path(__file__).resolve()
load_dotenv(_HERE.parents[2] / ".env")
load_dotenv(_HERE.parents[3] / ".env")

app = FastAPI(title="Cutaway API")
app.add_middleware(CORSMiddleware, allow_origin_regex=r"http://(localhost|127\.0\.0\.1):\d+",
                   allow_methods=["*"], allow_headers=["*"])


class Ask(BaseModel):
    question: QuestionRef
    settings: Settings = Field(default_factory=Settings)


def _question(ref: QuestionRef):
    try:
        return resolve(ref)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/meta")
def meta() -> dict:
    s = store()
    return {
        "questions": [{"index": i, "q": q["q"], "kind": q["kind"]} for i, q in enumerate(s.questions)],
        "strategies": STRATEGIES, "budgets": BUDGETS, "stats": s.raw["stats"],
        "llm": {"available": llm.available(), "model": llm.model_name()},
        "defaults": Settings().model_dump(mode="json"),
    }


@app.post("/api/assemble")
def assemble_request(body: Ask) -> dict:
    q = _question(body.question)
    a = build(q, body.settings)
    ev = evaluate(q, a)
    built = messages(q, a)
    return {
        "question": {"index": q.index, "text": q.text, "kind": q.kind, "reference": q.reference,
                     "cragType": q.crag_type, "cragAnswer": q.crag_answer, "queryTime": q.query_time,
                     "terms": q.terms, "docs": q.docs, "calls": q.calls,
                     "facts": [{"re": f.get("re")} for f in q.facts],
                     "distractors": [{"re": d["re"]} for d in q.distractors]},
        "entries": [d.model_dump(mode="json") for d in a.decisions],
        "budget": a.budget, "used": a.used, "free": a.free, "failed": a.failed,
        "requiredTotal": a.required_total,
        "counts": {c: a.tokens(c) for c in ("prompt", "tool", "doc", "reply")},
        "serialized": {"counted": built["counted"], "recount": built["recount"], "fits": built["fits"]},
        "evaluation": ev, "lesson": lesson(q, body.settings, a, ev), "compare": compare(q, body.settings),
    }


class RequestBody(Ask):
    full: bool = False


@app.post("/api/request")
def request_preview(body: RequestBody) -> dict:
    q = _question(body.question)
    a = build(q, body.settings)
    if a.failed:
        return {"request": {"error": "context_budget_exceeded", "required_tokens": a.required_total,
                            "budget": a.budget}, "counted": 0, "recount": 0}
    built = messages(q, a, shorten=not body.full)
    request = {"model": llm.model_name(), "max_completion_tokens": a.tokens("reply"),
               "messages": [{"role": "system", "content": built["system"]},
                            {"role": "user", "content": built["user_display"]}]}
    if built["tools"]:
        request["tools"] = built["tools"]
    return {"request": request, "counted": built["counted"], "recount": built["recount"]}


@app.post("/api/sweep")
def sweep_request(settings: Settings) -> dict:
    return _sweep(json.dumps(settings.model_dump(mode="json", include={"unit", "tools", "dedupe", "style", "reserve"}),
                             sort_keys=True))


_sweeps: dict[str, dict] = {}


def _sweep(key: str) -> dict:
    if key not in _sweeps:
        _sweeps[key] = sweep(Settings(**json.loads(key)))
    return _sweeps[key]


_answers: dict[str, dict] = {}


@app.post("/api/answer")
def answer(body: Ask) -> dict:
    if not llm.available():
        raise HTTPException(status_code=503, detail="No OpenAI key. Add OPENAI_API_KEY to .env and restart the API.")
    q = _question(body.question)
    key = json.dumps([q.text, body.settings.model_dump(mode="json"), llm.model_name()], sort_keys=True, default=sorted)
    if key in _answers:
        return {**_answers[key], "cached": True}
    result = llm.answer(q, build(q, body.settings))
    if "error" not in result:      # errors are not cached, so a retry can succeed
        _answers[key] = result
    return {**result, "cached": False}


_explainer: dict = {}


@app.get("/api/agent")
def agent_runs() -> dict:
    """Recorded agent runs for Demo 2, written by scripts/record_agent_runs.py."""
    path = DATASET.parent / "agent_runs.json"
    if not path.exists():
        raise HTTPException(404, "No agent runs have been recorded. Run scripts/record_agent_runs.py.")
    return json.loads(path.read_text())


@app.get("/api/explainer")
def explainer_figures() -> dict:
    """Everything the "How it works" page shows, computed once from the dataset."""
    if not _explainer:
        _explainer.update(explainer())
    return _explainer


@app.get("/api/docs/{key}")
def document(key: str) -> dict:
    doc = store().docs.get(key)
    if doc is None:
        raise HTTPException(status_code=404, detail="No such document.")
    return {"key": key, "title": doc["title"], "url": doc["url"], "site": doc["site"],
            "htmlTokens": doc["htmlTokens"], "n": doc["n"], "passages": doc["p"]}


@app.get("/api/tables")
def table_index() -> list[dict]:
    return tables.index()


@app.get("/api/tables/{name}")
def table(name: str, question: int | None = None) -> dict:
    if name not in tables.TABLES:
        raise HTTPException(status_code=404, detail="No such table.")
    return tables.table(name, question)

