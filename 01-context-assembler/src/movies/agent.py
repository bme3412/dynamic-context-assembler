"""An agent loop over the same data, run under three policies for what goes into each request.

The model and the tools are the same in every policy. Only the context differs:

everything   every archived page is loaded up front and the history is never trimmed
found        the pages the search returned for this question are loaded up front; history never trimmed
assembled    no pages up front; the request is rebuilt before every step: the agent searches when it
             needs text, and a large tool result is replaced by a one-line digest once it is two steps old
"""

from __future__ import annotations

import json
import re
import time
from typing import Any

from context_assembler import count_tokens

from . import tools
from .data import store
from .llm import _client, model_name

BUDGET = 128_000
RESERVE = 1_024
MAX_STEPS = 40
KEEP_ROUNDS = 2   # tool results from the two most recent steps stay in full
CLEAR_OVER = 150  # older results larger than this many tokens are replaced by a one-line digest

POLICIES = {
    "everything": {"name": "Send everything", "blurb": "All 37 archived pages go in up front. Nothing is ever removed."},
    "found": {"name": "Send what the search found",
              "blurb": "The pages the search returned for this question go in up front. Nothing is ever removed."},
    "assembled": {"name": "Assemble each step",
                  "blurb": "No pages up front. The agent searches when it needs text, and large tool results "
                           "are cut to a one-line digest once they have been read."},
}

RULE = ("Large tool results are shortened to a one-line digest two steps after you receive them. "
        "Call the tool again if you need the full result.")

# A final answer counts as matching when it contains the reference fact. Written by hand per question.
MATCHES = [
    r"tenet", r"coco", r"la la land\W+(has )?won (6|six)\b", r"lincoln\W+(has )?won (2|two)\b", r"shape of water",
    r"\b(11|eleven)\b",
    r"\b(never|no |not |none|didn.t|wasn.t|zero)", r"\b(never|no |not |none|didn.t|zero)",
    r"\b(never|no |not |none|didn.t|wasn.t|zero)",
]


LONG = len(MATCHES)   # index of the long task: every curated question in one run


def _task(index: int) -> dict:
    """The question text and the pages a search returns for it. The long task asks all nine at once."""
    s = store()
    if index < LONG:
        q = s.questions[index]
        return {"q": q["q"], "kind": q["kind"], "reference": q["reference"], "docs": list(dict.fromkeys(q["docs"]))}
    lines = "\n".join(f"{i}. {q['q']}" for i, q in enumerate(s.questions, start=1))
    return {"q": "Answer each of these questions about the Academy Awards. Work through them in order, then give "
                 "your final answers as a numbered list, one or two sentences each.\n\n" + lines,
            "kind": "Long task", "docs": list(s.docs),
            "reference": "\n".join(f"{i}. {q['reference']}" for i, q in enumerate(s.questions, start=1))}


def _grade(index: int, answer: str) -> dict:
    flags = re.IGNORECASE | re.DOTALL
    if index < LONG:
        return {"matches": bool(re.search(MATCHES[index], answer, flags))}
    parts = re.split(r"(?m)^\s*(\d)[.)]\s", answer)
    by_number = {int(parts[i]): parts[i + 1] for i in range(1, len(parts) - 1, 2)}
    right = [n for n in range(1, LONG + 1) if re.search(MATCHES[n - 1], by_number.get(n, ""), flags)]
    return {"matches": len(right) == LONG, "right": right, "of": LONG}


def _sources(keys: list[str]) -> str:
    s = store()
    return "\n\n".join(f"[{i}] {s.docs[k]['url']}\n{s.page_text(k)}" for i, k in enumerate(keys, start=1))


def _digest(name: str, result: dict, n: int) -> str:
    return tools.dumps({"digest": _summary(name, result), "full_result_tokens": n})


def _summary(name: str, result: dict) -> str:
    """One line a reader can check, whatever the tool returned."""
    if "error" in result:
        return str(result["error"])
    if "winner" in result:
        return f"{result['category']} {result['year']}: {result['winner']}"
    if "ceremonies" in result:
        parts = [f"{c['year']}: {c['wins']} wins from {c['nominations']} nominations" for c in result["ceremonies"]]
        return "; ".join(parts) or "No wins or nominations on record."
    if "winners" in result:
        return f"{len(result['winners'])} winners of {result['category']}, one per ceremony."
    if "results" in result:
        return f"{len(result['results'])} passages from " + ", ".join(
            sorted({re.sub(r"^https?://(www\.)?([^/]+).*", r"\2", r["source"]) for r in result["results"]}))
    return json.dumps(result)[:160]


def run(index: int, policy: str, client: Any | None = None) -> dict:
    """Run one curated question under one policy and record what was in the window at every step."""
    s = store()
    q = _task(index)
    assembled = policy == "assembled"
    page_keys = {"everything": list(s.docs), "found": q["docs"], "assembled": []}[policy]
    instructions = s.raw["system"] + ("\n\n" + RULE if assembled else "")
    sources = _sources(page_keys)
    system = instructions + ("\n\nSources:\n\n" + sources if sources else "")
    schemas = [t["schema"] for t in s.tools]
    tool_tokens = sum(count_tokens(json.dumps(x)) for x in schemas)
    client = client or _client()

    rounds: list[dict] = []   # one per completed step: the model's calls and their results
    steps: list[dict] = []
    started = time.perf_counter()
    answer, error = None, None

    for number in range(1, MAX_STEPS + 1):
        chat: list[dict] = [{"role": "system", "content": system}, {"role": "user", "content": q["q"]}]
        items = [
            {"cat": "prompt", "label": "Instructions and the question", "state": "kept",
             "n": count_tokens(instructions) + count_tokens(q["q"])},
            {"cat": "tool", "label": f"{len(schemas)} tool definitions", "state": "kept", "n": tool_tokens},
        ]
        if page_keys:
            items.append({"cat": "doc", "label": f"{len(page_keys)} web pages, in full", "state": "kept",
                          "n": count_tokens(sources)})
        for age, r in enumerate(reversed(rounds)):
            r["age"] = age
        for r in rounds:
            chat.append({"role": "assistant", "content": r["content"], "tool_calls": r["raw_calls"]})
            items.append({"cat": "turn", "label": f"The model's step {r['step']} requests", "state": "kept",
                          "n": r["call_tokens"]})
            for c in r["calls"]:
                clear = assembled and r["age"] >= KEEP_ROUNDS and c["tokens"] > CLEAR_OVER
                text = c["digest"] if clear else c["text"]
                chat.append({"role": "tool", "tool_call_id": c["id"], "content": text})
                label = f"{c['tool']} result from step {r['step']}"
                if clear:
                    items.append({"cat": "result", "label": label, "state": "cleared", "n": count_tokens(text),
                                  "was": c["tokens"]})
                else:
                    items.append({"cat": "result", "label": label, "n": c["tokens"],
                                  "state": "new" if r["age"] == 0 else "kept"})
        estimated = sum(i["n"] for i in items)
        if estimated + RESERVE > BUDGET:
            error = f"The request for step {number} is {estimated:,} tokens, over the {BUDGET:,}-token window."
            break
        t0 = time.perf_counter()
        try:
            response = client.chat.completions.create(
                model=model_name(), messages=chat, max_completion_tokens=RESERVE, parallel_tool_calls=False,
                tools=[{"type": "function", "function": x} for x in schemas])
        except Exception as exc:  # noqa: BLE001  the SDK raises several types; show whichever it was
            error = f"{type(exc).__name__}: {exc}"
            break
        message, usage = response.choices[0].message, response.usage
        details = getattr(usage, "prompt_tokens_details", None)
        step = {"step": number, "items": items, "estimated": estimated, "input_tokens": usage.prompt_tokens,
                "cached_tokens": getattr(details, "cached_tokens", 0) or 0,
                "output_tokens": usage.completion_tokens, "ms": round((time.perf_counter() - t0) * 1000),
                "calls": []}
        if number == 1:
            # Tool definitions are billed in the API's own format, so measure them from the first request.
            tool_tokens = max(usage.prompt_tokens - (estimated - tool_tokens), 0)
            items[1]["n"] = tool_tokens
            step["estimated"] = usage.prompt_tokens
        steps.append(step)
        calls = message.tool_calls or []
        if not calls:
            answer = message.content or ""
            break
        record = {"step": number, "content": message.content, "calls": [],
                  "raw_calls": [{"id": c.id, "type": "function",
                                 "function": {"name": c.function.name, "arguments": c.function.arguments}}
                                for c in calls],
                  "call_tokens": sum(count_tokens(c.function.name + c.function.arguments) for c in calls)}
        for c in calls:
            try:
                args = json.loads(c.function.arguments or "{}")
            except json.JSONDecodeError:
                args = {}
            result = tools.run(c.function.name, args)
            text = tools.dumps(result)
            n = count_tokens(text)
            record["calls"].append({"id": c.id, "tool": c.function.name, "text": text, "tokens": n,
                                    "digest": _digest(c.function.name, result, n)})
            step["calls"].append({"tool": c.function.name, "args": args, "tokens": n,
                                  "summary": _summary(c.function.name, result)})
        rounds.append(record)
    else:
        error = f"The agent was still calling tools after {MAX_STEPS} steps."

    out = {"question": index, "policy": policy, "model": model_name(), "steps": steps,
           "input_tokens": sum(x["input_tokens"] for x in steps),
           "cached_tokens": sum(x["cached_tokens"] for x in steps),
           "output_tokens": sum(x["output_tokens"] for x in steps),
           "peak": max((x["input_tokens"] for x in steps), default=0),
           "ms": round((time.perf_counter() - started) * 1000)}
    if error:
        out["error"] = error
    else:
        out["answer"] = answer
        out.update(_grade(index, answer or ""))
    return out


def meta() -> dict:
    s = store()
    return {"budget": BUDGET, "reserve": RESERVE, "policies": [{"id": k, **v} for k, v in POLICIES.items()],
            "corpus": {"pages": len(s.docs), "tokens": count_tokens(_sources(list(s.docs)))},
            "questions": [{"index": i, "q": t["q"], "kind": t["kind"], "reference": t["reference"],
                           "found": {"pages": len(t["docs"]), "tokens": count_tokens(_sources(t["docs"]))}}
                          for i, t in ((i, _task(i)) for i in range(LONG + 1))]}
