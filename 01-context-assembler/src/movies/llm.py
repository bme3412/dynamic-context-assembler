"""Sends the assembled request to an OpenAI model and runs any tool calls it makes."""

from __future__ import annotations

import json
import os
import time
from typing import Any

from context_assembler import Assembly, count_tokens

from . import tools
from .pipeline import Question, messages

DEFAULT_MODEL = "gpt-4.1-mini"
MAX_ROUNDS = 4


def model_name() -> str:
    return os.environ.get("OPENAI_MODEL", DEFAULT_MODEL)


def available() -> bool:
    return bool(os.environ.get("OPENAI_API_KEY"))


def _client():
    from openai import OpenAI
    return OpenAI()


def answer(question: Question, assembly: Assembly, client: Any | None = None) -> dict:
    """Run the request. Tool results are counted and must fit in what is left of the budget."""
    if assembly.failed:
        return {"error": "The required content does not fit the budget, so no request was sent."}
    built = messages(question, assembly)
    if not built["fits"]:
        return {"error": f"The serialized request is {built['recount']:,} tokens, over the budget."}
    client = client or _client()
    reserve = assembly.tokens("reply")
    chat: list[dict] = [{"role": "system", "content": built["system"]},
                        {"role": "user", "content": built["user"]}]
    estimated = built["recount"]
    steps, started = [], time.perf_counter()
    for _ in range(MAX_ROUNDS):
        kwargs: dict[str, Any] = {"model": model_name(), "messages": chat, "max_completion_tokens": reserve}
        if built["tools"]:
            kwargs["tools"] = built["tools"]
        t0 = time.perf_counter()
        try:
            response = client.chat.completions.create(**kwargs)
        except Exception as exc:  # noqa: BLE001  the SDK raises several types; show whichever it was
            return {"error": f"{type(exc).__name__}: {exc}", "steps": steps, "model": model_name()}
        message = response.choices[0].message
        usage = response.usage
        step = {"estimated_input": estimated, "input_tokens": usage.prompt_tokens,
                "output_tokens": usage.completion_tokens, "ms": round((time.perf_counter() - t0) * 1000),
                "finish": response.choices[0].finish_reason, "calls": []}
        steps.append(step)
        calls = message.tool_calls or []
        if not calls:
            return {"answer": message.content or "", "steps": steps, "model": model_name(),
                    "ms": round((time.perf_counter() - started) * 1000),
                    "input_tokens": sum(s["input_tokens"] for s in steps),
                    "output_tokens": sum(s["output_tokens"] for s in steps),
                    "truncated": response.choices[0].finish_reason == "length"}
        chat.append({"role": "assistant", "content": message.content,
                     "tool_calls": [{"id": c.id, "type": "function",
                                     "function": {"name": c.function.name, "arguments": c.function.arguments}}
                                    for c in calls]})
        # What the next request already holds: this request's real input plus the model's turn.
        running = usage.prompt_tokens + usage.completion_tokens
        for call in calls:
            try:
                arguments = json.loads(call.function.arguments or "{}")
            except json.JSONDecodeError:
                arguments = {}
            text = tools.dumps(tools.run(call.function.name, arguments))
            n = count_tokens(text)
            room = assembly.budget - reserve - running
            fits = n <= room
            if not fits:
                text = tools.dumps({"error": "result_too_large", "result_tokens": n, "tokens_available": max(room, 0),
                                    "hint": "Ask a narrower question or use a different tool."})
            running += count_tokens(text)
            step["calls"].append({"tool": call.function.name, "args": arguments, "tokens": n, "fits": fits,
                                  "result": json.loads(text)})
            chat.append({"role": "tool", "tool_call_id": call.id, "content": text})
        estimated = running
    return {"error": f"The model was still calling tools after {MAX_ROUNDS} rounds.", "steps": steps,
            "model": model_name()}
