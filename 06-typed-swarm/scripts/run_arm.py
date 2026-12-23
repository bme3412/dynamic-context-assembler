"""Run one arm of the swarm on a set of tasks and score each brief.

    uv run python scripts/run_arm.py --arm typed --set dev --run 1 [--tasks t01,t07]
      -> results/<arm>/<task>_r<run>.json: the case file (every hop), the log of every agent turn, the score
"""

from __future__ import annotations

import argparse
import json
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from swarm.config import MODEL, ROOT
from swarm.orchestrate import Run
from swarm.score import score
from swarm.search import Search
from swarm.state import Task
from swarm.text_arm import TextRun

PRICE = {"gpt-4.1-mini": (0.40, 0.10, 1.60)}       # USD per million tokens: input, cached input, output


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", choices=["typed", "text"], default="typed")
    ap.add_argument("--set", choices=["dev", "heldout"], default="dev")
    ap.add_argument("--run", type=int, default=1)
    ap.add_argument("--tasks", default="")
    args = ap.parse_args()
    tasks = [Task.model_validate_json(x) for x in (ROOT / "tasks" / "tasks.jsonl").open()]
    tasks = [t for t in tasks if t.split == args.set and (not args.tasks or t.id in args.tasks.split(","))]
    keys = {k["id"]: k["key"] for k in map(json.loads, (ROOT / "tasks" / "keys.jsonl").open())}
    search = Search()
    out_dir = ROOT / "results" / args.arm
    out_dir.mkdir(parents=True, exist_ok=True)

    def one(t: Task) -> dict:
        with tempfile.TemporaryDirectory() as tmp:
            r = Run(t, search, Path(tmp)) if args.arm == "typed" else TextRun(t, search, Path(tmp))
            try:
                out, err = r.run(), None
            except Exception as e:  # noqa: BLE001 - a crashed task is recorded, not fatal to the batch
                out, err = None, f"{type(e).__name__}: {e}"
        if args.arm == "typed":
            case = r.case
            findings, extra = case.findings, {"case": json.loads(case.model_dump_json())}
        else:
            findings = out or []
            extra = {"hops": r.hops, "findings": [json.loads(f.model_dump_json()) for f in findings]}
        s = score(findings, keys[t.id])
        tin = sum(x["input_tokens"] for x in r.log)
        tout = sum(x["output_tokens"] for x in r.log)
        pin, _, pout = PRICE[MODEL]
        rec = {"task": t.id, "arm": args.arm, "run": args.run, "model": MODEL, "score": s["score"],
               "score_items": s["items"], "error": err, "input_tokens": tin, "output_tokens": tout,
               "cost_usd": round((tin * pin + tout * pout) / 1e6, 4), "log": r.log, **extra}
        (out_dir / f"{t.id}_r{args.run}.json").write_text(json.dumps(rec, indent=1))
        unresolved = sum(len(x["issues"]) for x in r.log if x["attempt"] == max(
            y["attempt"] for y in r.log if y["role"] == x["role"] and y["round"] == x["round"]))
        n_facts = len(r.case.claims) if args.arm == "typed" else len(findings)
        print(f"{t.id} {t.brief:16} score {s['score']:.2f}  {'claims' if args.arm == 'typed' else 'findings'} "
              f"{n_facts:3}  turns {len(r.log):2}  "
              f"unresolved issues {unresolved}  ${rec['cost_usd']:.3f}" + (f"  ERROR {err}" if err else ""))
        return rec

    with ThreadPoolExecutor(4) as ex:
        recs = list(ex.map(one, tasks))
    n = len(recs)
    print(f"{args.arm} {args.set} r{args.run}: mean score {sum(r['score'] for r in recs) / n:.2f} over {n} tasks, "
          f"${sum(r['cost_usd'] for r in recs):.2f}")


if __name__ == "__main__":
    main()
