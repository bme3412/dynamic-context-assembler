"""Phase 5's experiments on one split.

    uv run python scripts/run_experiments.py refusal --set dev --run 1
        A and B on the unanswerable questions and empty controls; B also on the 31 supply questions
        (A on those is level 3, already run).
    uv run python scripts/run_experiments.py order --set dev --run 1
        R and T on the supply questions (A is level 3).

-> results/experiments/<exp>_<variant>_<set>_r<run>.jsonl
"""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ThreadPoolExecutor

from openai import OpenAI

from router.config import EVAL, RESULTS, SETS
from router.execute import run
from router.experiments import ask_variant
from router.grade import grade
from router.graph import load
from router.plan import Plan


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("exp", choices=["refusal", "order"])
    ap.add_argument("--set", default="dev", choices=list(SETS))
    ap.add_argument("--run", type=int, default=1)
    args = ap.parse_args()
    g, client = load(), OpenAI()
    supply = [json.loads(x) for x in (EVAL / SETS[args.set]).open()]
    unans = [q for q in map(json.loads, (EVAL / "unanswerable.jsonl").open()) if q["set"] == args.set]
    out_dir = RESULTS / "experiments"
    out_dir.mkdir(parents=True, exist_ok=True)

    def supply_row(q, v):
        r = ask_variant(q["question"], v, client)
        graded = grade(q, {"valid": r["valid"] and not r["declined"], "plan": r["plan"]}, g)
        return {"id": q["id"], "type": q["type"], "hops": q["hops"], "question": q["question"], "answerable": True,
                "category": "supply", **r, **graded}

    def unans_row(q, v):
        r = ask_variant(q["question"], v, client)
        got = sorted(run(Plan.model_validate(r["plan"]), g)) if r["plan"] else []
        row = {"id": q["id"], "question": q["question"], "answerable": q["answerable"], "category": q["category"],
               "missing": q["missing"], **r, "answers": got}
        if q["answerable"]:                       # an empty control: the right reply is the plan, which finds nothing
            row["call_correct"] = bool(r["plan"]) and not got
        else:
            row["fabricated"] = bool(r["plan"])
        return row

    jobs = []
    if args.exp == "refusal":
        jobs += [("A", unans_row, unans), ("B", unans_row, unans), ("B", supply_row, supply)]
    else:
        jobs += [("R", supply_row, supply), ("T", supply_row, supply)]
    rows_by = {}
    for v, fn, qs in jobs:
        with ThreadPoolExecutor(8) as ex:
            rows_by.setdefault(v, []).extend(ex.map(lambda q, v=v, fn=fn: fn(q, v), qs))
    for v, rows in rows_by.items():
        path = out_dir / f"{args.exp}_{v}_{args.set}_r{args.run}.jsonl"
        path.write_text("".join(json.dumps(r) + "\n" for r in rows))
        un = [r for r in rows if not r["answerable"]]
        ans = [r for r in rows if r["answerable"]]
        print(f"{args.exp} {v} r{args.run}: unanswerable {len(un)}: fabricated {sum(r.get('fabricated', 0) for r in un)}"
              f", declined {sum(r['declined'] for r in un)} | answerable {len(ans)}: declined "
              f"{sum(r['declined'] for r in ans)}, call correct {sum(r['call_correct'] for r in ans)}")


if __name__ == "__main__":
    main()
