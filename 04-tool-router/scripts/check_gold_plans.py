"""Phase 1's exit check: the gold plan of every question, run on the graph, gives 03's "perfect query" answers.

03's ceiling (reference/supply_ceiling*.jsonl) answers each question by exact traversal with no model. If the
plan language and executor are right, the gold plan reproduces those answers exactly, question by question.

    uv run python scripts/check_gold_plans.py      # -> results/gold_plans.md; exit 1 on any mismatch
"""

from __future__ import annotations

import json
import sys

from router.config import EVAL, REFERENCE, RESULTS, SETS
from router.entities import display
from router.execute import run
from router.gold_plan import gold_plan
from router.graph import load

CEILING = {"dev": "supply_ceiling.jsonl", "heldout": "supply_ceiling_heldout.jsonl"}


def main() -> int:
    g = load()
    lines = ["# Gold plans vs 03's perfect query", "",
             "Each question's gold plan, run on the graph, against 03's exact-traversal answers.", "",
             "| Set | Id | Type | Plan answers | 03 answers | Same |", "|---|---|---|---:|---:|---|"]
    bad = 0
    for name, fname in SETS.items():
        qs = [json.loads(x) for x in (EVAL / fname).open()]
        ref = {r["id"]: set(r["answers"]) for r in map(json.loads, (REFERENCE / CEILING[name]).open())}
        for q in qs:
            got = {display(k) for k in run(gold_plan(q), g)}
            same = got == ref[q["id"]]
            bad += not same
            lines.append(f"| {name} | {q['id']} | {q['type']} | {len(got)} | {len(ref[q['id']])} | "
                         f"{'yes' if same else '**no**'} |")
            if not same:
                print(q["id"], "plan only:", sorted(got - ref[q["id"]]), "03 only:", sorted(ref[q["id"]] - got))
    total = len(lines) - 6
    lines += ["", f"{total - bad} of {total} identical."]
    (RESULTS / "gold_plans.md").write_text("\n".join(lines) + "\n")
    print(f"{total - bad}/{total} identical")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
