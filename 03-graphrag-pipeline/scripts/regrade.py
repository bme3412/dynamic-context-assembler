"""Regrade saved runs against the current answer key, without calling a model.

Used when the key is corrected after a run: the predictions stay, precision / recall / F1 and the matches are
recomputed and the .md report rewritten. The context column ('in context', 'in facts', 'in rows') is left as it
was, since it needs the run's context.

    uv run python scripts/regrade.py results/sql_supply.jsonl --questions supply_questions.jsonl
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

from graphrag.config import PROJECT_ROOT
from graphrag.evaluate import score


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("results", nargs="+", type=Path)
    ap.add_argument("--questions", default="questions.jsonl")
    args = ap.parse_args()
    qs = {q["id"]: q for q in map(json.loads, (PROJECT_ROOT / "eval" / args.questions).open())}
    people = {r["owner_cik"]: r["owner_name_raw"] for r in csv.DictReader((PROJECT_ROOT / "gold" / "roles.csv").open())}
    companies = {r["cik"]: {"name": r["name"], "ticker": r["ticker"]}
                 for r in csv.DictReader((PROJECT_ROOT / "gold" / "companies.csv").open())}
    for path in args.results:
        rows = [json.loads(line) for line in path.open()]
        changed = 0
        for r in rows:
            q = qs[r["id"]]
            s = score(q, r["predicted"], people, companies)
            changed += abs(s.f1 - r["f1"]) > 1e-9
            r.update(gold=[a["name"] for a in q["answer"]], precision=s.precision, recall=s.recall, f1=s.f1,
                     matched=s.matched, false_positives=s.false_positives, missed=s.missed)
        path.write_text("".join(json.dumps(r) + "\n" for r in rows))
        md = path.with_suffix(".md")
        if md.exists():   # keep the report's prose, refresh its numbers: rebuild with the same report() call
            from graphrag.report import report
            head = md.read_text().splitlines()
            title, method = head[0].lstrip("# "), head[2].split(" `")[0]
            note = next((ln for ln in head[3:6] if ln.startswith("**")), "")
            label = note.split("**")[1] if note else "In context"
            md.write_text(report(rows, title, method, label, note) + "\n")
        print(f"{path.name}: {changed} of {len(rows)} questions changed; F1 "
              f"{sum(r['f1'] for r in rows) / len(rows):.3f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
