"""Summarise ladder runs into one table per set: results/ladder_<set>.md.

    uv run python scripts/summarize.py --set dev
"""

from __future__ import annotations

import argparse
import json
import statistics
from collections import defaultdict

from router.config import MODEL, PRICE, RESULTS
from router.route import LEVELS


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
             "Values are means over runs; n = questions per run."), "",
             ("| Level | Enforcement | Runs | n | Parsed | Schema-valid | Call correct | Call exact | Answer F1 | "
             "Input tok / q | Output tok / q | Cost / 100 q | Latency (s) |"),
             "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for level in sorted(runs):
        rs = runs[level]
        def m(f, rs=rs):
            return statistics.mean(statistics.mean(f(r) for r in rows) for rows in rs)
        lines.append(
            f"| {level} | {LEVELS[level]} | {len(rs)} | {len(rs[0])} | {m(lambda r: r['parsed']):.0%} | "
            f"{m(lambda r: r['valid']):.0%} | {m(lambda r: r['call_correct']):.0%} | {m(lambda r: r['call_exact']):.0%} | "
            f"{m(lambda r: r['f1']):.2f} | {m(lambda r: r['input_tokens']):,.0f} | {m(lambda r: r['output_tokens']):.0f} | "
            f"${m(cost) * 100:.3f} | {m(lambda r: r['latency_s']):.1f} |")
    lines += ["", "Wrong calls (first run):", ""]
    for level in sorted(runs):
        bad = [r for r in runs[level][0] if not r["call_correct"]]
        lines.append(f"- L{level}: " + (", ".join(f"{r['id']} ({r['type']}{'' if r['valid'] else ', invalid'})"
                                                  for r in bad) or "none"))
    out = RESULTS / f"ladder_{args.set}.md"
    out.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
