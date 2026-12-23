"""One agent turn: the model may call tools for a few rounds, then returns its answer.

Typed arm: the answer is decoded under a strict JSON Schema generated from a Pydantic model.
Text arm (phase 4): the answer is prose.
Every call's tokens, latency and tool calls are logged, so cost and behaviour can be read per hop.
"""

from __future__ import annotations

import copy
import json
import time
from collections.abc import Callable
from dataclasses import dataclass, field

from openai import BadRequestError, OpenAI
from pydantic import BaseModel

from .config import MODEL

_client: OpenAI | None = None


def client() -> OpenAI:
    global _client
    _client = _client or OpenAI()
    return _client


def strict_schema(model: type[BaseModel]) -> dict:
    """The model's JSON Schema in the subset strict mode accepts."""
    def fix(node):
        if isinstance(node, dict):
            for k in ("title", "default", "discriminator", "minItems", "maxItems"):
                node.pop(k, None)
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


def first_json(text: str) -> tuple[str, bool]:
    """The first complete JSON value in the text, and whether anything followed it. Strict mode with tools
    occasionally returns the answer followed by stray characters; the answer itself is complete."""
    s = text.lstrip()
    try:
        _, end = json.JSONDecoder().raw_decode(s)
    except json.JSONDecodeError:
        return text, False
    return s[:end], bool(s[end:].strip())


def salvage_items(text: str, key: str) -> list[dict]:
    """The complete objects of the array `key` in a JSON answer cut off at the output limit."""
    start = text.find(f'"{key}"')
    if start < 0:
        return []
    i = text.find("[", start)
    if i < 0:
        return []
    dec, out, i = json.JSONDecoder(), [], i + 1
    while True:
        while i < len(text) and text[i] in " \n\r\t,":
            i += 1
        try:
            obj, i = dec.raw_decode(text, i)
        except json.JSONDecodeError:
            return out
        if isinstance(obj, dict):
            out.append(obj)


@dataclass
class Tool:
    name: str
    description: str
    parameters: dict
    run: Callable[..., object]

    def spec(self) -> dict:
        return {"type": "function", "function": {"name": self.name, "description": self.description,
                                                 "parameters": self.parameters, "strict": True}}


@dataclass
class Turn:
    """What one agent turn did: its final text, and every call it made."""
    text: str
    calls: list[dict] = field(default_factory=list)
    tool_calls: list[dict] = field(default_factory=list)
    rejected: bool = False                 # the API refused the request (HTTP 400)

    @property
    def input_tokens(self) -> int:
        return sum(c["input_tokens"] for c in self.calls)

    @property
    def output_tokens(self) -> int:
        return sum(c["output_tokens"] for c in self.calls)


def run_turn(messages: list[dict], tools: list[Tool], output: type[BaseModel] | None, max_rounds: int = 8,
             model: str = MODEL) -> Turn:
    by_name = {t.name: t for t in tools}
    msgs, turn = list(messages), Turn(text="")
    fmt = ({"type": "json_schema", "json_schema": {"name": output.__name__, "strict": True,
                                                    "schema": strict_schema(output)}} if output else None)
    for r in range(max_rounds + 1):
        last = r == max_rounds
        kw = {"tools": [t.spec() for t in tools], "parallel_tool_calls": False} if tools and not last else {}
        if fmt:
            kw["response_format"] = fmt
        t0 = time.perf_counter()
        try:
            resp = client().chat.completions.create(model=model, temperature=0, messages=msgs,
                                                    max_completion_tokens=8000, **kw)
        except BadRequestError as e:          # e.g. the prompt filter's false positives: a failed turn, not a crash
            turn.calls.append({"input_tokens": 0, "output_tokens": 0, "cached_tokens": 0, "latency_s": 0.0,
                               "finish": f"rejected: {str(e.message)[:120]}"})
            turn.rejected = True
            return turn
        m, u = resp.choices[0].message, resp.usage
        turn.calls.append({"input_tokens": u.prompt_tokens, "output_tokens": u.completion_tokens,
                           "cached_tokens": getattr(u.prompt_tokens_details, "cached_tokens", 0) or 0,
                           "latency_s": round(time.perf_counter() - t0, 2),
                           "finish": resp.choices[0].finish_reason})
        if m.tool_calls and not last:
            msgs.append({"role": "assistant", "content": m.content, "tool_calls": [
                {"id": c.id, "type": "function", "function": {"name": c.function.name, "arguments": c.function.arguments}}
                for c in m.tool_calls]})
            for c in m.tool_calls:
                try:
                    args = json.loads(c.function.arguments or "{}")
                    result = by_name[c.function.name].run(**args)
                except Exception as e:  # noqa: BLE001 - a failed tool call is shown to the model
                    args, result = {"raw": (c.function.arguments or "")[:200]}, {"error": str(e)}
                turn.tool_calls.append({"tool": c.function.name, "args": args})
                msgs.append({"role": "tool", "tool_call_id": c.id, "content": json.dumps(result)[:20000]})
            continue
        turn.text = m.content or ""
        return turn
    return turn
