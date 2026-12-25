"""Answer a question from retrieved passages with an LLM, as a list of named entities with citations."""

from __future__ import annotations

import time

import openai
from pydantic import BaseModel, Field

from . import claude
from .config import SETTINGS

SYSTEM = """You answer questions about the SEC filings (10-K annual reports, proxy statements and \
subsidiary lists) of 26 US semiconductor and chip-equipment companies, using only the passages given.

Rules:
- The answer is a list of entities: people, companies, subsidiaries or firms. Give every entity that \
answers the question, each once, by its full name as the passages write it.
- Use only the passages. Do not use outside knowledge, even if you are sure of it.
- Each answer cites the ids of the passages that support it. If a question needs several facts, cite a \
passage for each.
- "The corpus" means these 26 companies, and only these: {corpus}. A company outside this list is never \
"in the corpus", even if a passage mentions it.
- If the passages do not contain the answer, return an empty list. A partial answer is better than a \
guess."""


class Entity(BaseModel):
    name: str
    passage_ids: list[str] = Field(description="ids of the passages that support this answer")


class Answer(BaseModel):
    reasoning: str = Field(description="one or two sentences on which passages give the answer")
    answers: list[Entity]


SYSTEM_FACTS = """You answer questions about 26 US semiconductor and chip-equipment companies using only the \
facts given. The facts come from a knowledge graph extracted from the companies' SEC filings (10-K annual \
reports, proxy statements, subsidiary lists). Each fact is one line with an id, like \
"[f3] Jane Doe DIRECTOR_OF Acme Corp [in corpus]".

Relations: DIRECTOR_OF (person sits on the company's board), OFFICER_OF (person is an executive officer, \
with a title), SUBSIDIARY_OF (company is a subsidiary of the other, with where it is incorporated), \
COMPETES_WITH (the first company names the second as a competitor in its 10-K), SUPPLIER_OF (supplier -> customer), \
AUDITED_BY, and summary lines "X has subsidiaries in: ...". All facts are current as of the filings.

Rules:
- The answer is a list of entities: people, companies, subsidiaries or firms. Give every entity that \
answers the question, each once, by its name as the facts write it.
- Use only the facts. Do not use outside knowledge, even if you are sure of it.
- Each answer cites the ids of the facts that support it (in `passage_ids`). If a question needs several \
facts, cite each.
- "The corpus" means these 26 companies, and only these: {corpus}. Companies marked [in corpus] are among \
them; a company outside this list is never "in the corpus".
- If the facts do not contain the answer, return an empty list. A partial answer is better than a guess."""


def format_passages(chunks: list[dict]) -> str:
    return "\n\n".join(f"<passage id=\"{c['id']}\">\n{c['header']}\n{c['text']}\n</passage>" for c in chunks)


def answer(question: str, chunks: list[dict], corpus: list[str], client=None, model: str | None = None) -> dict:
    """Answer from retrieved passages (hybrid RAG)."""
    return _ask(SYSTEM.format(corpus="; ".join(corpus)), format_passages(chunks), question, client, model)


def answer_from_facts(question: str, facts: str, corpus: list[str], client=None, model: str | None = None) -> dict:
    """Answer from graph facts (graph search)."""
    return _ask(SYSTEM_FACTS.format(corpus="; ".join(corpus)), f"Facts:\n{facts}", question, client, model)


def _ask(system: str, context: str, question: str, client, model: str | None) -> dict:
    model = model or SETTINGS.llm_model
    t0 = time.perf_counter()
    if claude.is_claude(model):
        out, error, tin, tout = claude.parse(client, model, [
            {"role": "system", "content": system},
            {"role": "user", "content": f"{context}\n\nQuestion: {question}"}], Answer)
        return {"answers": [e.model_dump() for e in out.answers] if out else [],
                "reasoning": out.reasoning if out else "", **({"error": error} if error else {}),
                "model": model, "input_tokens": tin, "output_tokens": tout,
                "llm_ms": round((time.perf_counter() - t0) * 1000)}
    from openai import OpenAI

    client = client or OpenAI()
    try:
        resp = client.chat.completions.parse(
            model=model,
            temperature=0,
            max_completion_tokens=2000,
            messages=[{"role": "system", "content": system},
                      {"role": "user", "content": f"{context}\n\nQuestion: {question}"}],
            response_format=Answer,
        )
    except openai.LengthFinishReasonError as exc:  # output looped to the cap: an empty answer, recorded
        u = exc.completion.usage
        return {"answers": [], "reasoning": "", "error": "length: the answer looped to the output cap",
                "model": model, "input_tokens": u.prompt_tokens, "output_tokens": u.completion_tokens,
                "llm_ms": round((time.perf_counter() - t0) * 1000)}
    parsed: Answer = resp.choices[0].message.parsed
    return {
        "answers": [e.model_dump() for e in parsed.answers],
        "reasoning": parsed.reasoning,
        "model": model,
        "input_tokens": resp.usage.prompt_tokens,
        "output_tokens": resp.usage.completion_tokens,
        "llm_ms": round((time.perf_counter() - t0) * 1000),
    }
