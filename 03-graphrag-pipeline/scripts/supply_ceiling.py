"""Ceiling for the supply questions: the same templates as make_supply_questions.py, run on the graph with no model.

Supply links, competitors and subsidiaries (nested ones included) are read from Postgres and mapped onto the answer
key's names; the templates then compute each answer exactly. Where this is wrong, the graph is wrong.
Supply links carry their kind (props.kind, from the supply extraction pass); a link without one is not a foundry.

    uv run python scripts/supply_ceiling.py                 # dev set      -> results/supply_ceiling.md
    uv run python scripts/supply_ceiling.py heldout --tag _x  # held-out set -> results/supply_ceiling_heldout_x.md (and .jsonl)
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import make_supply_questions as m  # noqa: E402

from graphrag.config import PROJECT_ROOT  # noqa: E402
from graphrag.db import connect  # noqa: E402
from graphrag.evaluate import name_matches, score  # noqa: E402

CORPUS = "SELECT company_id FROM graphrag.filings"


def key_of(name: str, ticker: str | None) -> str | None:
    if ticker and ticker in m.ENTITIES:
        return ticker
    return next((k for k, (n, al) in m.ENTITIES.items() if any(name_matches(name, x) for x in [n, *al])), None)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("set", nargs="?", default="dev", choices=sorted(m.SETS))
    ap.add_argument("--tag", default="")
    args = ap.parse_args()
    params = m.SETS[args.set]
    corpus = m.register_corpus()
    conn = connect()
    supply, unnamed = [], 0
    for sn, st, cn, ct, kind in conn.execute(
            "SELECT DISTINCT s.name, s.ticker, c.name, c.ticker, g.props->>'kind' FROM graphrag.edges g "
            "JOIN graphrag.entities s "
            "ON s.id = g.src_id JOIN graphrag.entities c ON c.id = g.dst_id WHERE g.rel = 'SUPPLIER_OF'"):
        a, b = key_of(sn, st), key_of(cn, ct)
        if a and b:
            supply.append({"supplier": a, "customer": b, "kind": kind or ""})
        else:
            unnamed += 1          # 'Customer A' and the like: true links the answer key can't name
    comps = [{"company": a, "competitor": b} for a, b in conn.execute(
        f"SELECT DISTINCT s.ticker, c.ticker FROM graphrag.edges g JOIN graphrag.entities s ON s.id = g.src_id "
        f"JOIN graphrag.entities c ON c.id = g.dst_id WHERE g.rel = 'COMPETES_WITH' "
        f"AND s.id IN ({CORPUS}) AND c.id IN ({CORPUS})")]
    subs = [{"parent_ticker": t, "jurisdiction": j} for t, j in conn.execute(f"""
        WITH RECURSIVE s AS (
          SELECT g.src_id AS id, g.props->>'jurisdiction' AS j, p.ticker AS t FROM graphrag.edges g
          JOIN graphrag.entities p ON p.id = g.dst_id WHERE g.rel = 'SUBSIDIARY_OF' AND p.id IN ({CORPUS})
          UNION
          SELECT g.src_id, g.props->>'jurisdiction', s.t FROM graphrag.edges g JOIN s ON g.dst_id = s.id
          WHERE g.rel = 'SUBSIDIARY_OF')
        SELECT DISTINCT t, j FROM s WHERE j IS NOT NULL""")]

    ceiling = {q["question"]: q for q in m.build(supply, comps, subs, corpus, params, allow_empty=True)}
    gold = [json.loads(line) for line in (PROJECT_ROOT / "eval" / params["out"]).open()]
    rows = []
    for g in gold:
        names = [a["name"] for a in ceiling[g["question"]]["answer"]]
        s = score(g, names, {}, {})
        rows.append({"id": g["id"], "type": g["type"], "hops": g["hops"], "answers": names, "f1": s.f1,
                     "matched": s.matched, "missed": s.missed, "fp": s.false_positives})

    by_type = defaultdict(list)
    for r in rows:
        by_type[(r["hops"], r["type"])].append(r["f1"])
    lines = [f"# Supply questions ({args.set}): graph ceiling", "",
             f"Exact traversal of the graph, no model. {len(rows)} questions; {len(supply)} supply links mapped to "
             f"named companies, {unnamed} unnamed ('Customer A') left out.", "",
             "| Hops | Type | n | F1 |", "|---:|---|---:|---:|"]
    lines += [f"| {h} | {t} | {len(v)} | {statistics.mean(v):.2f} |" for (h, t), v in sorted(by_type.items())]
    for h in (1, 2):
        lines.append(f"| {h} | **all {h}-hop** | {sum(r['hops'] == h for r in rows)} | "
                     f"**{statistics.mean(r['f1'] for r in rows if r['hops'] == h):.2f}** |")
    lines.append(f"| | **all** | {len(rows)} | **{statistics.mean(r['f1'] for r in rows):.2f}** |")
    lines += ["", "Errors:", ""]
    lines += [f"- {r['id']} {r['type']}: missed {r['missed']}, extra {r['fp']}" for r in rows if r["f1"] < 1]
    md = "\n".join(lines) + "\n"
    suffix = "" if args.set == "dev" else f"_{args.set}"
    (PROJECT_ROOT / "results" / f"supply_ceiling{suffix}{args.tag}.md").write_text(md)
    # Per question, for the site's "perfect query" tab.
    (PROJECT_ROOT / "results" / f"supply_ceiling{suffix}{args.tag}.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in rows))
    print(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
