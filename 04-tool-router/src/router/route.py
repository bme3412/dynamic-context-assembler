"""Levels 1-3 of the enforcement ladder: the same prompt and model, three ways of holding the output to the plan.

1  prompt:    the format is described in the prompt; the reply is parsed afterwards (a ```json fence is stripped
              and recorded).
2  json_mode: response_format json_object: the API guarantees JSON, of any shape.
3  strict:    response_format json_schema with strict: true: the API decodes under the plan's schema, enums
              included (OpenAI constrains the sampling server-side).

Each call returns what happened at every stage: the raw text, whether it parsed, whether it validated, and the
plan. Nothing is retried here (level 4 adds that).
"""

from __future__ import annotations

import copy
import json
import re
import time

from openai import OpenAI
from pydantic import ValidationError

from .config import MODEL
from .plan import Plan
from .prompt import messages

LEVELS = {0: "free SQL (03)", 1: "prompt", 2: "json_mode", 3: "strict"}
FENCE = re.compile(r"^\s*```(?:json)?\s*(.*?)\s*```\s*$", re.DOTALL)


def strict_schema() -> dict:
    """Plan's JSON Schema in the subset OpenAI's strict mode accepts: anyOf for unions (no oneOf or
    discriminator), const as a one-value enum, no titles, every property required, no extra properties."""
    def fix(node):
        if isinstance(node, dict):
            node.pop("title", None)
            node.pop("discriminator", None)
            if "oneOf" in node:
                node["anyOf"] = node.pop("oneOf")
            if "const" in node:
                node["enum"] = [node.pop("const")]
            if node.get("type") == "object" and "properties" in node:
                node["required"] = list(node["properties"])
                node["additionalProperties"] = False
            for v in node.values():
                fix(v)
        elif isinstance(node, list):
            for v in node:
                fix(v)
        return node
    return fix(copy.deepcopy(Plan.model_json_schema()))


def response_format(level: int) -> dict | None:
    if level == 2:
        return {"type": "json_object"}
    if level == 3:
        return {"type": "json_schema", "json_schema": {"name": "plan", "strict": True, "schema": strict_schema()}}
    return None


def parse(text: str) -> tuple[dict | None, bool, str | None]:
    """(object, fenced, error)."""
    m = FENCE.match(text or "")
    body, fenced = (m.group(1), True) if m else (text or "", False)
    try:
        obj = json.loads(body)
    except json.JSONDecodeError as e:
        return None, fenced, f"json: {e}"
    if not isinstance(obj, dict):
        return None, fenced, "json: not an object"
    return obj, fenced, None


def ask(question: str, level: int, client: OpenAI | None = None, model: str = MODEL) -> dict:
    client = client or OpenAI()
    kw = {"response_format": rf} if (rf := response_format(level)) else {}
    t0 = time.perf_counter()
    resp = client.chat.completions.create(model=model, temperature=0, messages=messages(question),
                                          max_completion_tokens=1000, **kw)
    msg, u = resp.choices[0].message, resp.usage
    out = {"level": level, "raw": msg.content, "refusal": getattr(msg, "refusal", None),
           "finish": resp.choices[0].finish_reason, "latency_s": round(time.perf_counter() - t0, 2),
           "input_tokens": u.prompt_tokens, "cached_tokens": getattr(u.prompt_tokens_details, "cached_tokens", 0) or 0,
           "output_tokens": u.completion_tokens, "parsed": False, "fenced": False, "valid": False,
           "plan": None, "error": None}
    obj, out["fenced"], out["error"] = parse(msg.content)
    if obj is None:
        return out
    out["parsed"] = True
    try:
        out["plan"] = Plan.model_validate(obj).model_dump(mode="json")
        out["valid"] = True
    except ValidationError as e:
        out["error"] = "schema: " + "; ".join(f"{'.'.join(map(str, x['loc']))}: {x['msg']}" for x in e.errors()[:3])
    return out
