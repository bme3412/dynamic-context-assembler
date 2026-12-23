"""Run levels of the ladder on a question set and grade every answer.

    uv run python scripts/run_ladder.py --levels 1 2 3 --set dev --run 1
      -> results/ladder/<set>_L<level>_r<run>.jsonl, one graded row per question

Calls run in parallel (8 at a time); each row records the raw reply, every stage's outcome, tokens and latency.
"""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ThreadPoolExecutor

from openai import OpenAI

from router.config import EVAL, MODEL, RESULTS, SETS
from router.grade import grade
from router.graph import load
from router.prompt import check_examples_are_not_questions
from router.route import ask


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--levels", type=int, nargs="+", default=[1, 2, 3])
    ap.add_argument("--set", default="dev", choices=list(SETS))
    ap.add_argument("--run", type=int, default=1)
    args = ap.parse_args()
    qs = [json.loads(x) for x in (EVAL / SETS[args.set]).open()]
    check_examples_are_not_questions([json.loads(x) for f in SETS.values() for x in (EVAL / f).open()])
    g, client = load(), OpenAI()
    out_dir = RESULTS / "ladder"
    out_dir.mkdir(parents=True, exist_ok=True)
    for level in args.levels:
        def one(q, level=level):
            r = ask(q["question"], level, client, graph=g)
            return {"id": q["id"], "type": q["type"], "hops": q["hops"], "question": q["question"],
                    "model": MODEL, **r, **grade(q, r, g)}
        with ThreadPoolExecutor(8) as ex:
            rows = list(ex.map(one, qs))
        path = out_dir / f"{args.set}_L{level}_r{args.run}.jsonl"
        path.write_text("".join(json.dumps(r) + "\n" for r in rows))
        n = len(rows)
        print(f"L{level}: parsed {sum(r['parsed'] for r in rows)}/{n}  valid {sum(r['valid'] for r in rows)}/{n}  "
              f"call correct {sum(r['call_correct'] for r in rows)}/{n}  "
              f"F1 {sum(r['f1'] for r in rows) / n:.2f}  -> {path.relative_to(RESULTS.parent)}")


if __name__ == "__main__":
    main()
