"""Phase 4: hybrid RAG baseline on eval/questions.jsonl.

For each question: BM25 + dense (top 100 each) -> RRF -> top k chunks -> the LLM answers with a list of
entities -> graded by set F1 against the answer key.

    uv run python scripts/run_baseline.py                # all questions, k = 10
    uv run python scripts/run_baseline.py --limit 5      # a quick look
    uv run python scripts/run_baseline.py --k 20

Writes results/baseline_k{k}.jsonl (one row per question, with retrieved ids and the grading) and
results/baseline_k{k}.md.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import time

from graphrag.answer import answer
from graphrag.config import PROJECT_ROOT, SETTINGS
from graphrag.db import connect
from graphrag.evaluate import score
from graphrag.report import mentioned, report
from graphrag.retrieve import BM25, Embedder, HybridRetriever, index_text

DATA, GOLD, RESULTS = PROJECT_ROOT / "data", PROJECT_ROOT / "gold", PROJECT_ROOT / "results"

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--k", type=int, default=10)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--tag", default="", help="suffix for the results files, for repeated runs (e.g. _r2)")
    ap.add_argument("--only", nargs="*", help="question ids")
    ap.add_argument("--questions", default="questions.jsonl",
                    help="question file in eval/, e.g. supply_questions.jsonl (use a --tag to keep results apart)")
    args = ap.parse_args()

    questions = [json.loads(line) for line in (PROJECT_ROOT / "eval" / args.questions).open()]
    if args.only:
        questions = [q for q in questions if q["id"] in args.only]
    questions = questions[:args.limit]
    manifest = [json.loads(line) for line in (DATA / "manifest.jsonl").open()]
    company_name = {r["ticker"]: r["company"] for r in manifest}
    corpus = [f"{name} ({t})" for t, name in sorted(company_name.items())]
    chunks = {c["id"]: c for c in map(json.loads, (DATA / "chunks.jsonl").open())}
    for c in chunks.values():
        c["header"] = f"{company_name[c['ticker']]} · {c['form']} · {c['section']}"
    people = {r["owner_cik"]: r["owner_name_raw"] for r in csv.DictReader((GOLD / "roles.csv").open())}
    companies = {r["cik"]: {"name": r["name"], "ticker": r["ticker"]} for r in csv.DictReader((GOLD / "companies.csv").open())}

    t0 = time.perf_counter()
    ids = list(chunks)
    bm25 = BM25(ids, [index_text(company_name[chunks[i]["ticker"]], chunks[i]["form"], chunks[i]["section"],
                                 chunks[i]["text"]) for i in ids])
    retriever = HybridRetriever(connect(), Embedder(), bm25)
    print(f"indexes ready in {time.perf_counter() - t0:.0f}s; {len(questions)} questions, k = {args.k}, "
          f"model {SETTINGS.llm_model}", flush=True)

    RESULTS.mkdir(exist_ok=True)
    out_path = RESULTS / f"baseline_k{args.k}{args.tag}.jsonl"
    rows = []
    with out_path.open("w") as out:
        for q in questions:
            t1 = time.perf_counter()
            hits = retriever.search(q["question"], k=args.k)["hits"]
            retrieval_ms = round((time.perf_counter() - t1) * 1000)
            ctx = [chunks[h.chunk_id] for h in hits]
            a = answer(q["question"], ctx, corpus)
            preds = [e["name"] for e in a["answers"]]
            s = score(q, preds, people, companies)
            in_ctx = [g for g in q["answer"] if any(mentioned(g, q["answer_kind"], c["text"], people, companies) for c in ctx)]
            row = {"id": q["id"], "type": q["type"], "hops": q["hops"], "question": q["question"],
                   "gold": [g["name"] for g in q["answer"]], "predicted": preds,
                   "precision": s.precision, "recall": s.recall, "f1": s.f1,
                   "matched": s.matched, "false_positives": s.false_positives, "missed": s.missed,
                   "answer_in_context": len(in_ctx) / len(q["answer"]),
                   "retrieved": [h.chunk_id for h in hits], "reasoning": a["reasoning"],
                   "input_tokens": a["input_tokens"], "output_tokens": a["output_tokens"],
                   "retrieval_ms": retrieval_ms, "llm_ms": a["llm_ms"], "model": a["model"]}
            rows.append(row)
            out.write(json.dumps(row) + "\n")
            print(f"{q['id']} {q['type']:30} F1 {s.f1:.2f}  in-context {row['answer_in_context']:.2f}  "
                  f"pred {preds[:4]}{'…' if len(preds) > 4 else ''}", flush=True)

    md = report(rows, f"Hybrid RAG baseline (k = {args.k})",
                f"BM25 + bge-small dense, top 100 each, RRF, top {args.k} chunks to",
                context_note=("**In context** is the share of gold answers named somewhere in the retrieved chunks: "
                              "an upper bound on what the model could have found. Where F1 is far below it, the "
                              "model missed what it was given; where both are low, retrieval missed."))
    (RESULTS / f"baseline_k{args.k}{args.tag}.md").write_text(md)
    print("\n" + md)
    return 0



if __name__ == "__main__":
    sys.exit(main())
