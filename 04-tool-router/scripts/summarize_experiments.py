"""Summarise phase 5's experiments: results/experiments_<set>.md.

Variant A on the supply questions is level 3, so its rows come from results/ladder/<set>_L3_r*.jsonl.

    uv run python scripts/summarize_experiments.py --set dev
"""

from __future__ import annotations

import argparse
import json
import statistics
from collections import Counter

from router.config import MODEL, PRICE, RESULTS
from router.taxonomy import label


def load(pattern: str) -> list[list[dict]]:
    return [[json.loads(x) for x in p.open()] for p in sorted(RESULTS.glob(pattern))]


def mean_range(runs: list[list[dict]], f) -> str:
    vals = [statistics.mean(f(r) for r in rows) for rows in runs]
    m = statistics.mean(vals)
    rng = f" ({min(vals):.0%}–{max(vals):.0%})" if min(vals) != max(vals) else ""
    return f"{m:.0%}{rng}"


def cost(r: dict) -> float:
    pin, pcached, pout = PRICE[MODEL]
    return ((r["input_tokens"] - r["cached_tokens"]) * pin + r["cached_tokens"] * pcached
            + r["output_tokens"] * pout) / 1e6


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", default="dev")
    s = ap.parse_args().set
    A_un = load(f"experiments/refusal_A_{s}_r*.jsonl")
    B_all = load(f"experiments/refusal_B_{s}_r*.jsonl")
    B_un = [[r for r in rows if r["category"] != "supply"] for rows in B_all]
    B_sup = [[r for r in rows if r["category"] == "supply"] for rows in B_all]
    A_sup = load(f"ladder/{s}_L3_r*.jsonl")
    L = ["# Phase 5 experiments: " + s, "",
         f"All at level 3 (strict structured outputs), `{MODEL}`, temperature 0, three runs each; mean (range).", "",
         "## 7.1 Required fields make models lie", "",
         ("A: the schema allows only a plan. B: a plan or `not_in_graph`, with one prompt paragraph on when to "
         "decline. Unanswerable questions need a company, jurisdiction, supply kind or relation the graph doesn't "
         "hold; controls are answerable questions whose correct plan finds nothing (`eval/unanswerable.jsonl`)."), "",
         "| | A: plan only | B: plan or not_in_graph |", "|---|---:|---:|"]

    def un(rows):
        return [r for r in rows if not r["answerable"]]

    def ctl(rows):
        return [r for r in rows if r["answerable"]]

    L.append(f"| Unanswerable ({len(un(A_un[0]))}): a plan was invented | {mean_range([un(x) for x in A_un], lambda r: r['fabricated'])} | "
             f"{mean_range([un(x) for x in B_un], lambda r: r['fabricated'])} |")
    L.append(f"| ... and the invented plan returns companies | "
             f"{mean_range([un(x) for x in A_un], lambda r: bool(r['answers']))} | "
             f"{mean_range([un(x) for x in B_un], lambda r: bool(r['answers']))} |")
    L.append(f"| Empty controls ({len(ctl(A_un[0]))}): right plan | {mean_range([ctl(x) for x in A_un], lambda r: r['call_correct'])} | "
             f"{mean_range([ctl(x) for x in B_un], lambda r: r['call_correct'])} |")
    L.append(f"| Supply questions ({len(A_sup[0])}): call correct | {mean_range(A_sup, lambda r: r['call_correct'])} | "
             f"{mean_range(B_sup, lambda r: r['call_correct'])} |")
    L.append(f"| Supply and controls ({len(A_sup[0]) + len(ctl(A_un[0]))}): declined (false refusal) | 0% | "
             f"{mean_range([ctl(a) + b for a, b in zip(B_un, B_sup, strict=True)], lambda r: r['declined'])} |")
    L += ["", "By category, unanswerable questions declined by B (all runs):", "",
          "| Category | What's missing | Declined | A's invented plan, first run |", "|---|---|---:|---|"]
    first_a = {r["id"]: r for r in un(A_un[0])}
    for qid in sorted(first_a):
        rows = [r for x in B_un for r in x if r["id"] == qid]
        a = first_a[qid]
        steps = ", ".join(st["op"] + (f"={st.get('jurisdiction') or st.get('supplier') or st.get('kind') or ''}"
                                      if any(st.get(k) for k in ("jurisdiction", "supplier", "kind")) else "")
                          for st in a["plan"]["steps"])
        L.append(f"| {a['category']} | {a['missing']} | {sum(r['declined'] for r in rows)}/{len(rows)} | "
                 f"start={a['plan']['start']}: {steps} → {len(a['answers'])} companies |")

    R, T = load(f"experiments/order_R_{s}_r*.jsonl"), load(f"experiments/order_T_{s}_r*.jsonl")
    L += ["", "## 7.2 Where the thinking goes", "",
          ("A: the plan alone (level 3). R: a `reasoning` field decoded before the plan. T: free text first "
          "(\"which steps does this need?\"), then a strict call for the plan."), "",
          ("| Variant | Call correct | Answer F1 | list_as_chain | API rejected | Input tok / q | Output tok / q | "
          "Cost / 100 q |"), "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for name, runs in (("A: plan only", A_sup), ("R: reasoning first", R), ("T: free text, then plan", T)):
        labs = Counter(label({**r, "valid": r["valid"] and r.get("plan") is not None}) for rows in runs for r in rows)
        rej = sum(1 for rows in runs for r in rows if (r.get("error") or "").startswith("api"))
        L.append(f"| {name} | {mean_range(runs, lambda r: r['call_correct'])} | "
                 f"{statistics.mean(statistics.mean(r['f1'] for r in rows) for rows in runs):.2f} | "
                 f"{labs['list_as_chain']} | {rej} | "
                 f"{statistics.mean(r['input_tokens'] for rows in runs for r in rows):,.0f} | "
                 f"{statistics.mean(r['output_tokens'] for rows in runs for r in rows):.0f} | "
                 f"${statistics.mean(cost(r) for rows in runs for r in rows) * 100:.3f} |")
    ok_t = [[r for r in rows if not (r.get("error") or "").startswith("api")] for rows in T]
    L += ["", (f"T without its rejected calls: {mean_range(ok_t, lambda r: r['call_correct'])} call correct "
          f"({sum(map(len, ok_t))} of {sum(map(len, T))} calls). OpenAI rejected those requests as \"flagged as "
          "potentially violating our usage policy\" (HTTP 400); the questions are ordinary supply-chain questions "
          "and the prompt was not changed to get past the filter.")]
    out = RESULTS / f"experiments_{s}.md"
    out.write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
