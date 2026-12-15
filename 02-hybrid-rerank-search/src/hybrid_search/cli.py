"""hybrid-search ingest | search | eval"""

from __future__ import annotations

import argparse
import textwrap
import time
from dataclasses import replace

from .config import SETTINGS


def cmd_ingest(args: argparse.Namespace) -> None:
    from . import db
    from .data import load
    from .dense import Embedder

    settings = replace(SETTINGS, dataset=args.dataset)
    ds = load(args.dataset, settings.data_dir)
    docs = list(ds.corpus.values())
    print(f"{ds.name}: {len(docs):,} documents, {len(ds.queries)} labelled test queries")

    t0 = time.perf_counter()
    embeddings = Embedder(settings).embed_documents([d.passage for d in docs])
    print(f"embedded in {time.perf_counter() - t0:.1f}s")

    conn = db.connect(settings)
    db.create_schema(conn, settings, reset=True)
    db.insert(conn, docs, embeddings, settings)
    t0 = time.perf_counter()
    db.create_indexes(conn, settings)
    print(f"wrote {db.count(conn, settings):,} rows into {settings.table}, built GIN + HNSW indexes in {time.perf_counter() - t0:.1f}s")


def cmd_search(args: argparse.Namespace) -> None:
    from .components import Components
    from .pipeline import SearchStack

    c = Components.open(replace(SETTINGS, dataset=args.dataset))
    retrievers = {
        "bm25": [c.bm25], "pg_fts": [c.pg_fts], "dense": [c.dense],
        "hybrid": [c.bm25, c.dense],
    }[args.mode]
    stack = SearchStack(retrievers, c.docs, None if args.no_rerank else c.reranker, c.settings)
    stack.search(args.query)  # warm-up so the timings below are steady-state
    trace = stack.search(args.query, k=args.k)

    print(f"\n{stack.name}\n")
    for stage, ms in trace.timings_ms.items():
        print(f"  {stage:<8} {ms:7.1f} ms   {len(trace.stages[stage])} results")
    print(f"  {'total':<8} {trace.total_ms:7.1f} ms\n")

    # Where did each final hit sit in each earlier stage?
    positions = {s: {h.doc_id: i for i, h in enumerate(hits, 1)} for s, hits in trace.stages.items()}
    for i, hit in enumerate(trace.final, 1):
        doc = c.docs[hit.doc_id]
        came_from = "  ".join(f"{s}#{positions[s].get(hit.doc_id, '-')}" for s in trace.stages if s != "rerank")
        print(f"{i:>2}. [{hit.doc_id}] {doc.title}")
        print(f"    score {hit.score:.3f}   {came_from}")
        print(textwrap.indent(textwrap.shorten(doc.text, 220), "    "))


def cmd_eval(args: argparse.Namespace) -> None:
    from .components import Components
    from .data import load
    from .evaluate import run_ablation, to_markdown, write_results

    settings = replace(SETTINGS, dataset=args.dataset)
    ds = load(args.dataset, settings.data_dir)
    total = len(ds.queries)
    if args.limit:
        keep = list(ds.queries)[: args.limit]
        ds.queries = {q: ds.queries[q] for q in keep}
    c = Components.open(settings)
    print(f"evaluating {len(ds.queries)} queries")
    res = run_ablation(c, ds, settings)
    res["queries_total"] = total  # the full test set; `queries` is how many were run
    write_results(res, settings)
    print("\n" + to_markdown(res), flush=True)
    print(f"written to {settings.results_stem}.md")


def main() -> None:
    p = argparse.ArgumentParser(prog="hybrid-search")
    sub = p.add_subparsers(dest="cmd", required=True)

    i = sub.add_parser("ingest", help="download a BEIR dataset, embed it and load Postgres")
    i.add_argument("--dataset", default=SETTINGS.dataset)
    i.set_defaults(fn=cmd_ingest)

    s = sub.add_parser("search", help="run one query and show every stage")
    s.add_argument("query")
    s.add_argument("--dataset", default=SETTINGS.dataset)
    s.add_argument("--mode", choices=["bm25", "pg_fts", "dense", "hybrid"], default="hybrid")
    s.add_argument("--no-rerank", action="store_true")
    s.add_argument("-k", type=int, default=10)
    s.set_defaults(fn=cmd_search)

    e = sub.add_parser("eval", help="run the ablation over the labelled test queries")
    e.add_argument("--dataset", default=SETTINGS.dataset)
    e.add_argument("--limit", type=int, help="only the first N queries (quick check)")
    e.set_defaults(fn=cmd_eval)

    args = p.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
