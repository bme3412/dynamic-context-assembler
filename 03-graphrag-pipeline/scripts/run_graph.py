"""Phase 7: answer the eval questions from the graph.

    uv run python scripts/run_graph.py graph             # local graph search on the resolved graph
    uv run python scripts/run_graph.py graph-noresolve   # the same, people keyed by exact string
    uv run python scripts/run_graph.py sql               # text-to-SQL over the Postgres graph
    uv run python scripts/run_graph.py sql --limit 5

Writes results/<mode>.jsonl (one row per question) and results/<mode>.md, in the baseline's format.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import time

from graphrag.answer import answer_from_facts
from graphrag.config import PROJECT_ROOT, SETTINGS
from graphrag.db import connect
from graphrag.evaluate import score
from graphrag.graph import build, load_corpus
from graphrag.graph_search import neighbourhood
from graphrag.report import mentioned, report
from graphrag.text2sql import answer_sql

GOLD, RESULTS = PROJECT_ROOT / "gold", PROJECT_ROOT / "results"
TITLES = {
    "graph": ("Local graph search", "Link the question to corpus companies, expand up to 3 hops, facts to",
              "**In facts** is the share of gold answers named somewhere in the facts given to the model."),
    "graph-noresolve": ("Local graph search, no entity resolution",
                        "As graph search, but people keyed by the exact string extracted; facts to",
                        "**In facts** is the share of gold answers named somewhere in the facts given to the model."),
    "sql": ("Text-to-SQL", "One read-only SELECT over entities and edges, one retry on error, written by",
            "**In rows** is the share of gold answers named somewhere in the query's result rows."),
}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=sorted(TITLES))
    ap.add_argument("--limit", type=int)
    ap.add_argument("--tag", default="", help="suffix for the results files, for repeated runs (e.g. _r2)")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--questions", default="questions.jsonl",
                    help="question file in eval/, e.g. supply_questions.jsonl (use a --tag to keep results apart)")
    args = ap.parse_args()

    questions = [json.loads(line) for line in (PROJECT_ROOT / "eval" / args.questions).open()]
    if args.only:
        questions = [q for q in questions if q["id"] in args.only]
    questions = questions[:args.limit]
    corpus, _ = load_corpus()
    corpus_list = [f"{c['name']} ({t})" for t, c in sorted(corpus.items())]
    people = {r["owner_cik"]: r["owner_name_raw"] for r in csv.DictReader((GOLD / "roles.csv").open())}
    companies = {r["cik"]: {"name": r["name"], "ticker": r["ticker"]} for r in csv.DictReader((GOLD / "companies.csv").open())}

    t0 = time.perf_counter()
    g = build(resolve=args.mode != "graph-noresolve") if args.mode.startswith("graph") else None
    conn = connect() if args.mode == "sql" else None
    print(f"{args.mode}: ready in {time.perf_counter() - t0:.1f}s; {len(questions)} questions, model {SETTINGS.llm_model}",
          flush=True)

    RESULTS.mkdir(exist_ok=True)
    rows = []
    with (RESULTS / f"{args.mode}{args.tag}.jsonl").open("w") as out:
        for q in questions:
            t1 = time.perf_counter()
            if g is not None:
                nb = neighbourhood(q["question"], g)
                retrieval_ms = round((time.perf_counter() - t1) * 1000)
                a = answer_from_facts(q["question"], nb["facts"], corpus_list)
                context = nb["facts"]
                extra = {"seeds": nb["seeds"], "n_facts": nb["n_facts"],
                         "cited_chunks": sorted({c for e in a["answers"] for f in e["passage_ids"]
                                                 for c in nb["sources"].get(f, [])}),
                         "reasoning": a["reasoning"]}
            else:
                retrieval_ms = 0
                a = answer_sql(q["question"], conn, [f"{t} = {c['name']}" for t, c in sorted(corpus.items())])
                context = "\n".join(e["name"] for e in a["answers"])
                extra = {"sql": a["sql"], "error": a["error"], "attempts": len(a["attempts"]), "n_rows": a["n_rows"],
                         "columns": a["columns"], "rows": a["rows"]}
            preds = [e["name"] for e in a["answers"]]
            s = score(q, preds, people, companies)
            in_ctx = [x for x in q["answer"] if mentioned(x, q["answer_kind"], context, people, companies)]
            row = {"id": q["id"], "type": q["type"], "hops": q["hops"], "question": q["question"],
                   "gold": [x["name"] for x in q["answer"]], "predicted": preds,
                   "precision": s.precision, "recall": s.recall, "f1": s.f1, "matched": s.matched,
                   "false_positives": s.false_positives, "missed": s.missed,
                   "answer_in_context": len(in_ctx) / len(q["answer"]), **extra,
                   "input_tokens": a["input_tokens"], "output_tokens": a["output_tokens"],
                   "retrieval_ms": retrieval_ms, "llm_ms": a["llm_ms"], "model": a["model"]}
            rows.append(row)
            out.write(json.dumps(row) + "\n")
            print(f"{q['id']} {q['type']:30} F1 {s.f1:.2f}  pred {preds[:4]}{'…' if len(preds) > 4 else ''}"
                  + (f"  ERROR {a['error'][:60]}" if args.mode == "sql" and a["error"] else ""), flush=True)

    title, method, note = TITLES[args.mode]
    label = "In rows" if args.mode == "sql" else "In facts"
    md = report(rows, title, method, context_label=label, context_note=note)
    if args.mode == "sql":
        failed = sum(1 for r in rows if r["error"])
        retried = sum(1 for r in rows if r["attempts"] > 1)
        md += f"\nQueries that failed after the retry: {failed}; questions that needed the retry: {retried}.\n"
    (RESULTS / f"{args.mode}{args.tag}.md").write_text(md)
    print("\n" + md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
