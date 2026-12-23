"""Phase 5's variants of level 3 (strict structured outputs). Same model, temperature, prompt and plan schema as
level 3; each changes one thing.

7.1, a way out:
  A  the plan only (level 3 as is). The model must write a plan, even for a question the graph can't answer.
  B  {"answer": plan | not_in_graph}. The prompt gains one paragraph saying when to decline.
7.2, where the thinking goes:
  R  {"reasoning": str, "plan": plan}: reasoning is decoded first, then the plan.
  T  two calls: free text first ("which steps does this need?"), then a strict call for the plan alone.
"""

from __future__ import annotations

import time
from typing import Literal

from openai import BadRequestError, OpenAI
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .config import MODEL
from .plan import Plan
from .prompt import SYSTEM
from .route import parse, strict_schema

LAST = "Return only the plan, as one JSON object."
assert SYSTEM.endswith(LAST)
BASE = SYSTEM[: -len(LAST)]


class NotInGraph(BaseModel):
    model_config = ConfigDict(extra="forbid")
    op: Literal["not_in_graph"]
    missing: Literal["company", "jurisdiction", "kind", "relation"] = Field(
        description="What the question needs that the graph doesn't hold")
    reason: str


class Answer(BaseModel):
    model_config = ConfigDict(extra="forbid")
    answer: Plan | NotInGraph


class Reasoned(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reasoning: str = Field(description="Which steps the question needs, briefly")
    plan: Plan


DECLINE = """If the question needs a company, jurisdiction or kind of supplier that is not listed above, or a kind \
of fact the graph doesn't hold (auditors, people, revenue, dates, ownership), don't write a plan: answer \
{"op": "not_in_graph", "missing": "company" | "jurisdiction" | "kind" | "relation", "reason": "..."}. \
A question about listed companies whose answer may be empty still gets a plan.

Return one JSON object: {"answer": <the plan, or the not_in_graph object>}."""

SYSTEMS = {
    "A": SYSTEM,
    "B": BASE + DECLINE,
    "R": BASE + 'Return one JSON object: {"reasoning": "<which steps the question needs, briefly>", "plan": <the plan>}.',
    "T": BASE + "First explain, in a few sentences, which steps and arguments the question needs. Don't write the "
                "plan or any JSON yet.",
}


def _schema(model: type[BaseModel], name: str) -> dict:
    s = strict_schema(model)
    return {"type": "json_schema", "json_schema": {"name": name, "strict": True, "schema": s}}


FORMATS = {"A": _schema(Plan, "plan"), "B": _schema(Answer, "answer"), "R": _schema(Reasoned, "reasoned")}


def _call(client, model, msgs, fmt) -> tuple[str, object, float]:
    t0 = time.perf_counter()
    kw = {"response_format": fmt} if fmt else {}
    r = client.chat.completions.create(model=model, temperature=0, messages=msgs, max_completion_tokens=1000, **kw)
    return r.choices[0].message.content or "", r.usage, time.perf_counter() - t0


def ask_variant(question: str, variant: str, client: OpenAI | None = None, model: str = MODEL) -> dict:
    client = client or OpenAI()
    msgs = [{"role": "system", "content": SYSTEMS[variant]}, {"role": "user", "content": question}]
    try:
        return _ask(client, model, msgs, variant)
    except BadRequestError as e:          # kept as a failed row: e.g. a request the API's prompt filter rejects
        return {"variant": variant, "raw": None, "latency_s": 0.0, "calls": 0, "input_tokens": 0, "cached_tokens": 0,
                "output_tokens": 0, "valid": False, "declined": False, "plan": None, "decline": None,
                "error": f"api {e.status_code}: {str(e.message)[:160]}"}


def _ask(client, model, msgs, variant) -> dict:
    usages, lat, extra = [], 0.0, {}
    if variant == "T":
        text, u, dt = _call(client, model, msgs, None)
        usages.append(u)
        lat += dt
        extra["thinking"] = text
        msgs = msgs + [{"role": "assistant", "content": text},
                       {"role": "user", "content": "Now return the plan, as one JSON object."}]
        raw, u, dt = _call(client, model, msgs, FORMATS["A"])
    else:
        raw, u, dt = _call(client, model, msgs, FORMATS[variant])
    usages.append(u)
    lat += dt
    out = {"variant": variant, "raw": raw, "latency_s": round(lat, 2), "calls": len(usages),
           "input_tokens": sum(x.prompt_tokens for x in usages),
           "cached_tokens": sum((getattr(x.prompt_tokens_details, "cached_tokens", 0) or 0) for x in usages),
           "output_tokens": sum(x.completion_tokens for x in usages),
           "valid": False, "declined": False, "plan": None, "decline": None, "error": None, **extra}
    obj, _, out["error"] = parse(raw)
    if obj is None:
        return out
    try:
        if variant == "B":
            a = Answer.model_validate(obj).answer
            if isinstance(a, NotInGraph):
                out["declined"], out["decline"], out["valid"] = True, a.model_dump(), True
                return out
            out["plan"] = a.model_dump(mode="json")
        elif variant == "R":
            r = Reasoned.model_validate(obj)
            out["plan"], out["reasoning"] = r.plan.model_dump(mode="json"), r.reasoning
        else:
            out["plan"] = Plan.model_validate(obj).model_dump(mode="json")
        out["valid"] = True
    except ValidationError as e:
        out["error"] = "schema: " + "; ".join(f"{'.'.join(map(str, x['loc']))}: {x['msg']}" for x in e.errors()[:3])
    return out
