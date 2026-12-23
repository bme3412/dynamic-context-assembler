"""Shared by every eval runner: whether a gold answer is named in a text, and the results report."""

from __future__ import annotations

import statistics
from collections import defaultdict

from .evaluate import _norm, split_form4_name
from .gold import company_key
from .text import fold

TYPE_ORDER = ["board", "officer", "lookup_consultant", "lookup_solicitor", "shared_director", "officer_on_board",
              "subsidiary", "director_elsewhere_subsidiary", "competitor_director_elsewhere",
              "competitor_shared_director"]


def mentioned(gold: dict, kind: str, text: str, people: dict, companies: dict) -> bool:
    """Is the gold answer named anywhere in this text? (Surname for people; name or ticker otherwise.)
    An upper bound on what the reader could have found in its context."""
    t = " " + _norm(fold(text)) + " "
    key = gold["id"].split(":", 1)[1]
    if kind == "person":
        surname, _ = split_form4_name(people[key])
        return f" {' '.join(surname)} " in t
    if kind == "company":
        c = companies[key]
        return f" {_norm(company_key(c['name']))} " in t or f" {c['ticker'].lower()} " in t
    return any(f" {_norm(company_key(n))} " in t for n in [gold["name"], *gold.get("aliases", [])])


def report(rows: list[dict], title: str, method: str, context_label: str = "In context",
           context_note: str = "") -> str:
    """Markdown: F1, precision, recall and the context column by question type and by hops."""
    def agg(rs):
        return (statistics.mean(r["f1"] for r in rs), statistics.mean(r["precision"] for r in rs),
                statistics.mean(r["recall"] for r in rs), statistics.mean(r["answer_in_context"] for r in rs))

    lines = [f"# {title}", "", f"{method} `{rows[0]['model']}`. {len(rows)} questions; mean over questions.", ""]
    if context_note:
        lines += [context_note, ""]
    lines += [f"| Hops | Type | n | F1 | Precision | Recall | {context_label} |", "|---:|---|---:|---:|---:|---:|---:|"]
    by_type = defaultdict(list)
    for r in rows:
        by_type[r["type"]].append(r)
    for t in sorted(by_type, key=lambda t: (by_type[t][0]["hops"], TYPE_ORDER.index(t) if t in TYPE_ORDER else 99)):
        f1, p, rc, ic = agg(by_type[t])
        lines.append(f"| {by_type[t][0]['hops']} | {t} | {len(by_type[t])} | {f1:.2f} | {p:.2f} | {rc:.2f} | {ic:.2f} |")
    lines += ["", f"| Hops | n | F1 | Precision | Recall | {context_label} |", "|---:|---:|---:|---:|---:|---:|"]
    for h in sorted({r["hops"] for r in rows}):
        rs = [r for r in rows if r["hops"] == h]
        f1, p, rc, ic = agg(rs)
        lines.append(f"| {h} | {len(rs)} | {f1:.2f} | {p:.2f} | {rc:.2f} | {ic:.2f} |")
    f1, p, rc, ic = agg(rows)
    lines.append(f"| **all** | {len(rows)} | **{f1:.2f}** | {p:.2f} | {rc:.2f} | {ic:.2f} |")
    lines += ["", (f"Tokens per question: {statistics.mean(r['input_tokens'] for r in rows):,.0f} in, "
                   f"{statistics.mean(r['output_tokens'] for r in rows):,.0f} out. "
                   f"Latency p50: retrieval {statistics.median(r['retrieval_ms'] for r in rows):,.0f} ms, "
                   f"LLM {statistics.median(r['llm_ms'] for r in rows):,.0f} ms.")]
    return "\n".join(lines) + "\n"
