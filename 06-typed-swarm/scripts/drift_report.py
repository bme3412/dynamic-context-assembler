"""Phase 5: brief scores and drift per arm, over every run of a split -> results/drift_<set>.md.

    uv run python scripts/drift_report.py --set dev
"""

from __future__ import annotations

import argparse
import json
import statistics
from collections import defaultdict

from swarm.config import RESULTS, ROOT
from swarm.drift import drift
from swarm.state import Task


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", default="dev")
    s = ap.parse_args().set
    tasks = {t.id: t for t in (Task.model_validate_json(x) for x in (ROOT / "tasks" / "tasks.jsonl").open())}
    keys = {k["id"]: k["key"] for k in map(json.loads, (ROOT / "tasks" / "keys.jsonl").open())}
    ids = {tid for tid, t in tasks.items() if t.split == s}
    lines = [f"# Drift and brief scores: {s}", "", ("Definitions in `src/swarm/drift.py`. Mean over runs; range "
             "across runs in brackets."), "",
             ("| Arm | Runs | Brief score | Research recall | Lost after research | Invented after research | "
             "Carried wrong | Counts right | Cost / task |"), "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    per_brief = defaultdict(dict)
    for arm in ("typed", "text"):
        runs = defaultdict(list)
        for p in sorted((RESULTS / arm).glob("t*_r*.json")):
            tid, run = p.stem.split("_r")
            if tid in ids and run != "0":
                runs[int(run)].append(json.loads(p.read_text()))
        if not runs:
            continue
        scores, tot_runs = [], []
        for _rn, recs in sorted(runs.items()):
            scores.append(statistics.mean(r["score"] for r in recs))
            tot = defaultdict(int)
            for r in recs:
                for k, v in drift(r, keys[r["task"]]).items():
                    tot[k] += v
            tot_runs.append(tot)
            for b in ("dependence", "shared_suppliers", "rival_geography"):
                per_brief[(arm, b)].setdefault("s", []).extend(r["score"] for r in recs if tasks[r["task"]].brief == b)
        agg = defaultdict(int)
        for t in tot_runs:
            for k, v in t.items():
                agg[k] += v
        cost = statistics.mean(r["cost_usd"] for recs in runs.values() for r in recs)

        def rng(v):
            return f" ({min(v):.2f}–{max(v):.2f})" if len(v) > 1 else ""
        lines.append(
            f"| {arm} | {len(runs)} | {statistics.mean(scores):.2f}{rng(scores)} | "
            f"{agg['handed'] / agg['gold']:.0%} ({agg['handed']}/{agg['gold']}) | "
            f"{agg['lost'] / max(agg['handed'], 1):.0%} ({agg['lost']}/{agg['handed']}) | {agg['invented']} | "
            f"{agg['carried_wrong']} | {agg['counts_right']}/{agg['counts']} | ${cost:.3f} |")
    typed = [json.loads(p.read_text()) for p in sorted((RESULTS / "typed").glob("t*_r*.json"))
             if p.stem.split("_r")[0] in ids and p.stem.split("_r")[1] != "0"]
    if typed:
        turns = [x for r in typed for x in r["log"]]
        lines += ["", (f"Typed arm only, over {len(typed)} task runs: handoff-check issues raised "
                      f"{sum(len(x['issues']) for x in turns)}; items dropped by an agent answering a check "
                      f"{sum(x.get('dropped_on_check', 0) for x in turns)}; answers cut off at the output limit "
                      f"{sum(bool(x.get('truncated')) for x in turns)} (complete items salvaged "
                      f"{sum(x.get('salvaged', 0) for x in turns)}).")]
    lines += ["", "Brief score by template (all runs):", "", "| Template | Typed | Text |", "|---|---:|---:|"]
    for b in ("dependence", "shared_suppliers", "rival_geography"):
        cells = [f"{statistics.mean(per_brief[(a, b)]['s']):.2f}" if per_brief[(a, b)].get("s") else "–"
                 for a in ("typed", "text")]
        lines.append(f"| {b} | {cells[0]} | {cells[1]} |")
    out = RESULTS / f"drift_{s}.md"
    out.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
