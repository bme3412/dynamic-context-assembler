"""Phase 7: what the extracted graph itself can answer, with no model in the loop.

Each templated question type gets its exact traversal, written by hand and run on the in-memory graph:
the answer a perfect query would return. That separates the quality of the graph (extraction and
resolution) from the quality of the query mode, and runs the resolution ablation without model noise.
The lookups (consultants, proxy solicitors) have no relation in the schema, so the ceiling there is 0.

    uv run python scripts/graph_ceiling.py      # -> results/graph_ceiling.md
"""

from __future__ import annotations

import csv
import json
import statistics
import sys
from collections import defaultdict

from graphrag.ceiling import answer
from graphrag.config import PROJECT_ROOT
from graphrag.evaluate import score
from graphrag.graph import build
from graphrag.report import TYPE_ORDER

GOLD, RESULTS = PROJECT_ROOT / "gold", PROJECT_ROOT / "results"
def main() -> int:
    questions = [json.loads(line) for line in (PROJECT_ROOT / "eval" / "questions.jsonl").open()]
    people = {r["owner_cik"]: r["owner_name_raw"] for r in csv.DictReader((GOLD / "roles.csv").open())}
    companies = {r["cik"]: {"name": r["name"], "ticker": r["ticker"]} for r in csv.DictReader((GOLD / "companies.csv").open())}
    results = {}
    for label, resolve in (("resolved", True), ("exact strings", False)):
        g = build(resolve=resolve)
        results[label] = {q["id"]: score(q, answer(q, g), people, companies) for q in questions}
    by_type = defaultdict(list)
    for q in questions:
        by_type[q["type"]].append(q)
    lines = ["# The graph's ceiling", "",
             ("F1 of a hand-written exact traversal per question type, run on the extracted graph with no model: "
             "what a perfect query would get. *Exact strings* keys people by the name as extracted (no entity "
             "resolution)."), "", "| Hops | Type | n | Resolved | Exact strings |", "|---:|---|---:|---:|---:|"]
    for t in sorted(by_type, key=lambda t: (by_type[t][0]["hops"], TYPE_ORDER.index(t))):
        qs = by_type[t]
        cells = " | ".join(f"{statistics.mean(results[lab][q['id']].f1 for q in qs):.2f}" for lab in results)
        lines.append(f"| {qs[0]['hops']} | {t} | {len(qs)} | {cells} |")
    lines += ["", "| Hops | n | Resolved | Exact strings |", "|---:|---:|---:|---:|"]
    for h in (1, 2, 3):
        qs = [q for q in questions if q["hops"] == h]
        cells = " | ".join(f"{statistics.mean(results[lab][q['id']].f1 for q in qs):.2f}" for lab in results)
        lines.append(f"| {h} | {len(qs)} | {cells} |")
    cells = " | ".join(f"**{statistics.mean(results[lab][q['id']].f1 for q in questions):.2f}**" for lab in results)
    lines.append(f"| **all** | {len(questions)} | {cells} |")
    md = "\n".join(lines) + "\n"
    (RESULTS / "graph_ceiling.md").write_text(md)
    print(md)
    for q in questions:
        s = results["resolved"][q["id"]]
        if s.f1 < 1 and q["type"] not in ("lookup_consultant", "lookup_solicitor"):
            print(f"{q['id']} {q['type']:30} F1 {s.f1:.2f}  FP {s.false_positives[:4]}  missed {s.missed[:4]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
