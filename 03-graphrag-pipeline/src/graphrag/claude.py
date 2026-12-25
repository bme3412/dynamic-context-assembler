"""Claude as the answering model, for the second-model comparison. Prompts, schemas and grading are the ones
the gpt-4.1-mini runs used. Two things can't be matched: Claude Opus 5.5 takes no temperature, and it always
thinks before it answers, so effort is set explicitly and recorded here."""

from __future__ import annotations

import anthropic
from pydantic import BaseModel

EFFORT = "medium"
MAX_TOKENS = 16_000  # covers thinking as well as the answer


def is_claude(model: str) -> bool:
    return model.startswith("claude-")


def parse(client, model: str, messages: list[dict], schema: type[BaseModel]):
    """One structured call: (parsed or None, error or None, input tokens, output tokens). No fallback model is
    configured, so every answer comes from `model`; a refusal or a cut-off is recorded as a failed answer."""
    client = client or anthropic.Anthropic(max_retries=5)
    system = "\n\n".join(m["content"] for m in messages if m["role"] == "system")
    turns = [m for m in messages if m["role"] != "system"]
    # create() with the schema, not parse(): parse() raises on a cut-off or refused reply, losing its usage.
    resp = client.messages.create(
        model=model, max_tokens=MAX_TOKENS, system=system, messages=turns,
        output_config={"effort": EFFORT,
                       "format": {"type": "json_schema", "schema": anthropic.transform_schema(schema)}})
    tin, tout = resp.usage.input_tokens, resp.usage.output_tokens
    if resp.stop_reason != "end_turn":
        return None, f"stop_reason: {resp.stop_reason}", tin, tout
    text = "".join(b.text for b in resp.content if b.type == "text")
    return schema.model_validate_json(text), None, tin, tout
