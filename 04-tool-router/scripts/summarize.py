"""Summarise ladder runs into one table per set: results/ladder_<set>.md.

    uv run python scripts/summarize.py --set dev
"""

from __future__ import annotations

import argparse
import json
import statistics
from collections import Counter, defaultdict

from router.config import MODEL, PRICE, RESULTS
from router.route import LEVELS
from router.taxonomy import label


def cost(r: dict) -> float:
    pin, pcached, pout = PRICE[r.get("model", MODEL)]
    fresh = r["input_tokens"] - r["cached_tokens"]
    return (fresh * pin + r["cached_tokens"] * pcached + r["output_tokens"] * pout) / 1e6


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", default="dev")
    args = ap.parse_args()
    runs = defaultdict(list)                      # level -> list of runs (each a list of rows)
    for p in sorted((RESULTS / "ladder").glob(f"{args.set}_L*_r*.jsonl")):
        level = int(p.stem.split("_L")[1].split("_")[0])
        runs[level].append([json.loads(x) for x in p.open()])
    lines = [f"# Enforcement ladder: {args.set}", "",
             (f"Same prompt, same model (`{MODEL}`, temperature 0), same questions; only the enforcement changes. "
              "Level 0 is project 03's free text-to-SQL (its own prompt, one retry on a failed query), regraded here "
              "by id. Values are means over runs, with the range across runs in brackets; n = questions per run. "
              "For level 0, 'parsed' and 'schema-valid' mean the query ran."), "",
             ("| Level | Enforcement | Runs | n | Parsed | Schema-valid | Call correct | Answer F1 | 1-hop F1 | 2-hop F1 | "
              "Input tok / q | Output tok / q | Cost / 100 q | Latency (s) |"),
             "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for level in sorted(runs):
        rs = runs[level]

        def per_run(f, rs=rs, hops=None):
            return [statistics.mean(f(r) for r in rows if hops is None or r["hops"] == hops) for rows in rs]

        def m(f, rs=rs, hops=None):
            return statistics.mean(per_run(f, rs, hops))

        def rng(vals, fmt):
            return f" ({fmt(min(vals))}–{fmt(max(vals))})" if len(vals) > 1 and min(vals) != max(vals) else ""

        cc, ff = per_run(lambda r: r["call_correct"]), per_run(lambda r: r["f1"])
        lines.append(
            f"| {level} | {LEVELS[level]} | {len(rs)} | {len(rs[0])} | {m(lambda r: r['parsed']):.0%} | "
            f"{m(lambda r: r['valid']):.0%} | {statistics.mean(cc):.0%}{rng(cc, '{:.0%}'.format)} | "
            f"{statistics.mean(ff):.2f}{rng(ff, '{:.2f}'.format)} | {m(lambda r: r['f1'], hops=1):.2f} | "
            f"{m(lambda r: r['f1'], hops=2):.2f} | {m(lambda r: r['input_tokens']):,.0f} | "
            f"{m(lambda r: r['output_tokens']):.0f} | ${m(cost) * 100:.3f} | {m(lambda r: r['latency_s']):.1f} |")

    plan_levels = [lv for lv in sorted(runs) if lv > 0]
    labels = ["invalid", "list_as_chain", "wrong_direction", "wrong_entity", "wrong_argument", "extra_step",
              "missing_step", "wrong_shape", "graph_gap"]
    counts = {lv: Counter(label(r) for rows in runs[lv] for r in rows) for lv in plan_levels}
    lines += ["", ("Why calls went wrong, summed over all runs (`src/router/taxonomy.py`). graph_gap is a right call "
              "whose answer is still wrong, because of the graph."), "",
              "| Label | " + " | ".join(f"L{lv}" for lv in plan_levels) + " |",
              "|---|" + "---:|" * len(plan_levels)]
    for lab in labels:
        lines.append(f"| {lab} | " + " | ".join(str(counts[lv][lab]) for lv in plan_levels) + " |")
    lines.append("| *right* | " + " | ".join(str(counts[lv]["right"]) for lv in plan_levels) + " |")
    lines += ["", "Wrong calls in every run:", ""]
    for level in sorted(runs):
        always = set.intersection(*({r["id"] for r in rows if not r["call_correct"]} for rows in runs[level]))
        lines.append(f"- L{level}: " + (", ".join(sorted(always)) or "none"))
    out = RESULTS / f"ladder_{args.set}.md"
    out.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
