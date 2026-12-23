"""Levels 1-4 of the enforcement ladder: the same prompt and model, three ways of holding the output to the plan.

1  prompt:    the format is described in the prompt; the reply is parsed afterwards (a ```json fence is stripped
              and recorded).
2  json_mode: response_format json_object: the API guarantees JSON, of any shape.
3  strict:    response_format json_schema with strict: true: the API decodes under the plan's schema, enums
              included (OpenAI constrains the sampling server-side).

Each call returns what happened at every stage: the raw text, whether it parsed, whether it validated, and the
plan.
4  checked:   level 3, then the semantic checks in validators.py; problems go back to the model (at most two
              retries). Tokens and latency are summed over attempts; every attempt is kept.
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

LEVELS = {0: "free SQL (03)", 1: "prompt", 2: "json_mode", 3: "strict", 4: "strict + checks + retry"}
FENCE = re.compile(r"^\s*```(?:json)?\s*(.*?)\s*```\s*$", re.DOTALL)


def strict_schema(model: type = Plan) -> dict:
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
    return fix(copy.deepcopy(model.model_json_schema()))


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


def _attempt(client: OpenAI, model: str, msgs: list[dict], level: int) -> dict:
    kw = {"response_format": rf} if (rf := response_format(min(level, 3))) else {}
    t0 = time.perf_counter()
    resp = client.chat.completions.create(model=model, temperature=0, messages=msgs,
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


def ask(question: str, level: int, client: OpenAI | None = None, model: str = MODEL, graph=None,
        max_retries: int = 2) -> dict:
    """Levels 1-3: one call. Level 4: strict, then the semantic checks; a hard issue, or a soft one the model has
    not yet confirmed, goes back to the model with the checks' messages, at most max_retries times."""
    client = client or OpenAI()
    if level < 4:
        return _attempt(client, model, messages(question), level)
    from .validators import check
    msgs, attempts, prev = messages(question), [], None
    for k in range(max_retries + 1):
        a = _attempt(client, model, msgs, level)
        issues = check(Plan.model_validate(a["plan"]), graph) if a["valid"] else []
        hard = [i for i in issues if i.hard]
        confirmed = bool(issues) and not hard and prev is not None and a["plan"] == prev
        attempts.append({**{x: a[x] for x in ("raw", "valid", "plan", "error", "input_tokens", "output_tokens",
                                                  "cached_tokens", "latency_s")},
                         "issues": [i.__dict__ for i in issues], "confirmed": confirmed})
        if a["valid"] and (not issues or confirmed):
            break
        if k == max_retries:
            break
        problems = [i.message for i in issues] if a["valid"] else [a["error"] or "the reply was not a valid plan"]
        msgs = msgs + [{"role": "assistant", "content": a["raw"] or ""},
                       {"role": "user", "content": "The plan was checked and has a problem:\n"
                        + "\n".join(f"- {m}" for m in problems) + "\nReturn the corrected plan."}]
        prev = a["plan"]
    out = dict(a)
    for x in ("input_tokens", "output_tokens", "cached_tokens", "latency_s"):
        out[x] = round(sum(t[x] for t in attempts), 2) if x == "latency_s" else sum(t[x] for t in attempts)
    out["attempts"] = attempts
    out["retries"] = len(attempts) - 1
    out["first_plan"] = attempts[0]["plan"]
    return out
