"""Phase 7: the comparison table across modes and repeated runs -> results/comparison.md.

    uv run python scripts/compare.py

Each mode's results/<mode>.jsonl plus any repeats (<mode>_r2.jsonl, ...). F1 is the mean over questions,
then over runs; "range" is the lowest and highest overall F1 of a single run. The ceiling row is the exact
traversal from scripts/graph_ceiling.py (no model, so no variance).
"""

from __future__ import annotations

import json
import re
import statistics
import sys
from collections import defaultdict

from graphrag.config import PROJECT_ROOT
from graphrag.report import TYPE_ORDER

RESULTS = PROJECT_ROOT / "results"
MODES = [("baseline_k10", "Hybrid RAG (baseline)"), ("graph", "Local graph search"), ("sql", "Text-to-SQL"),
         ("graph-noresolve", "Graph search, no resolution")]
LOOKUPS = ("lookup_consultant", "lookup_solicitor")
GROUPS = [("1-hop graph", lambda r: r["hops"] == 1 and r["type"] not in LOOKUPS),
          ("Lookups", lambda r: r["type"] in LOOKUPS), ("2-hop", lambda r: r["hops"] == 2),
          ("3-hop", lambda r: r["hops"] == 3), ("All", lambda r: True)]


def runs_of(mode: str) -> list[list[dict]]:
    paths = sorted(p for p in RESULTS.glob(f"{mode}*.jsonl") if re.fullmatch(rf"{re.escape(mode)}(_r\d+)?\.jsonl", p.name))
    return [[json.loads(line) for line in p.open()] for p in paths]


def mean(xs) -> float:
    xs = list(xs)
    return statistics.mean(xs) if xs else float("nan")


def main() -> int:
    data = {m: runs_of(m) for m, _ in MODES}
    lines = ["# Comparison", "",
             ("Mean F1 over questions, averaged over runs. *1-hop graph* leaves out the lookups (compensation "
             "consultant, proxy solicitor), which are shown separately: the schema has no relation for them."), "",
             "| Mode | Runs | " + " | ".join(g for g, _ in GROUPS) + " | Range (All) | Tokens / q | p50 ms |",
             "|---|---:|" + "---:|" * (len(GROUPS) + 3)]
    for m, label in MODES:
        runs = data[m]
        if not runs:
            continue
        cells = []
        for gname, pred in GROUPS:
            v = mean(mean(r["f1"] for r in run if pred(r)) for run in runs)
            cells.append(f"**{v:.2f}**" if gname == "All" else f"{v:.2f}")
        alls = [mean(r["f1"] for r in run) for run in runs]
        rows = [r for run in runs for r in run]
        lines.append(f"| {label} | {len(runs)} | " + " | ".join(cells) +
                     f" | {min(alls):.2f}–{max(alls):.2f} | {mean(r['input_tokens'] + r['output_tokens'] for r in rows):,.0f} | "
                     f"{statistics.median(r['retrieval_ms'] + r['llm_ms'] for r in rows):,.0f} |")
    ceiling = RESULTS / "graph_ceiling.md"
    if ceiling.exists():
        lines += ["", ("Ceiling (exact traversal of the extracted graph, no model): see "
                  "[graph_ceiling.md](graph_ceiling.md).")]
    lines += ["", "## By question type (F1, mean over runs)", "",
              "| Hops | Type | n | " + " | ".join(label for m, label in MODES if data[m]) + " |",
              "|---:|---|---:|" + "---:|" * sum(1 for m, _ in MODES if data[m])]
    by = {m: defaultdict(list) for m, _ in MODES}
    for m, _ in MODES:
        for run in data[m]:
            per = defaultdict(list)
            for r in run:
                per[r["type"]].append(r["f1"])
            for t, v in per.items():
                by[m][t].append(mean(v))
    base = data["baseline_k10"][0]
    n = defaultdict(int)
    hops = {}
    for r in base:
        n[r["type"]] += 1
        hops[r["type"]] = r["hops"]
    for t in sorted(n, key=lambda t: (hops[t], TYPE_ORDER.index(t))):
        cells = " | ".join(f"{mean(by[m][t]):.2f}" for m, _ in MODES if data[m])
        lines.append(f"| {hops[t]} | {t} | {n[t]} | {cells} |")
    md = "\n".join(lines) + "\n"
    (RESULTS / "comparison.md").write_text(md)
    print(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
