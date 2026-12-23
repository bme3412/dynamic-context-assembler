"""Phase 0's exit check: the copied labels against this project's passages.

1. Every labelled supply and competitor sentence is found in a passage of the filer's 10-K (swarm.labels.quote_in:
   quote marks, dashes, spaces and case normalised; a "..." cut or " | " table break may separate segments).
   A sentence the filing itself repeats is found in more than one passage, and is listed.
2. Every labelled subsidiary name appears in its company's Exhibit 21 passages.
3. Search recall: for each company, one or two plain queries per relation over its own 10-K (top 8 each); the
   share of the labelled passages they return. A measure of what the Researcher can find, not a test to pass.

    uv run python scripts/check_labels.py      # -> results/labels.md; exit 1 if any sentence is found nowhere
"""

from __future__ import annotations

import csv
import sys
from collections import defaultdict

from swarm.config import GOLD, RESULTS
from swarm.labels import name_in, quote_in
from swarm.search import Search

QUERIES = {"supply": ["suppliers foundries manufacture wafers assembly test contract manufacturers",
                      "customers accounted for revenue distributors"],
           "competitors": ["competitors compete competition"]}


def main() -> int:
    s = Search()
    tenk = defaultdict(list)
    ex21 = defaultdict(str)
    for p in s.passages:
        if p["form"] == "10-K":
            tenk[p["ticker"]].append(p)
        else:
            ex21[p["ticker"]] += "\n" + p["text"]
    lines, bad = ["# Labels against passages", ""], 0
    where: dict[str, list[tuple[str, str]]] = defaultdict(list)          # relation -> (ticker, passage id)
    for rel, fname, filer_col in (("supply", "supply.csv", "filer"), ("competitors", "competitors.csv", "company")):
        rows = list(csv.DictReader((GOLD / fname).open()))
        counts = defaultdict(int)
        for r in rows:
            hits = [p for p in tenk[r[filer_col]] if quote_in(p["text"], r["quote"])]
            counts[min(2, len(hits))] += 1
            if not hits:
                bad += 1
                print(f"{rel} {r[filer_col]}: found in no passage: {r['quote'][:90]}")
            elif len(hits) > 1:
                print(f"{rel} {r[filer_col]}: the filing repeats it, {len(hits)} passages: {r['quote'][:70]}")
            if hits:
                where[rel].append((r[filer_col], hits[0]["id"]))
        lines.append(f"- {rel}: {len(rows)} labelled sentences; in exactly one passage {counts[1]}, in none "
                     f"{counts[0]}, in several because the filing repeats it {counts[2]}")
    subs = list(csv.DictReader((GOLD / "subsidiaries.csv").open()))
    found = sum(name_in(ex21[r["parent_ticker"]], r["subsidiary"]) for r in subs)
    lines.append(f"- subsidiaries: {found} of {len(subs)} names found in their company's Exhibit 21 passages")
    lines += ["", "Search recall (plain queries per company over its own 10-K):", ""]
    for rel, pairs in where.items():
        by_co = defaultdict(set)
        for t, pid in pairs:
            by_co[t].add(pid)
        hit = tot = 0
        for t, pids in by_co.items():
            got = {h["id"] for q in QUERIES[rel] for h in s.search(q, company=t, form="10-K", k=8)}
            hit += len(pids & got)
            tot += len(pids)
        qs = " + ".join(f"“{q}”" for q in QUERIES[rel])
        lines.append(f"- {rel}: {hit} of {tot} labelled passages ({hit / tot:.0%}), top 8 of each of {qs}")
    lines.append("")
    lines.append(f"Passages: {len(s.passages):,} ({sum(len(v) for v in tenk.values()):,} from 10-Ks).")
    (RESULTS / "labels.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
