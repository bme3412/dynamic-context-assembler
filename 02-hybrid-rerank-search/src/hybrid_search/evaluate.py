"""Ablation: run every stage alone and in combination over the labelled queries.

Each configuration is a real `SearchStack` timed end to end per query, so latency numbers are
what a caller would see, not estimates. Writes `results/ablation.md` and `results/ablation.json`.
"""

from __future__ import annotations

import json
import platform
import time
from dataclasses import asdict, dataclass, replace

from .config import SETTINGS, Settings
from .data import Dataset
from .dense import DenseRetriever
from .metrics import mrr_at_k, ndcg_at_k, percentile, recall_at_k
from .pipeline import SearchStack


@dataclass
class Row:
    config: str
    ndcg10: float
    mrr10: float
    recall10: float
    recall100: float
    p50_ms: float
    p95_ms: float
    stage_ms: dict[str, float]  # mean per stage


def _mean(xs: list[float]) -> float:
    return sum(xs) / len(xs)


def run_config(stack: SearchStack, ds: Dataset, label: str | None = None) -> Row:
    ndcg, mrr, r10, r100, totals = [], [], [], [], []
    stage_sums: dict[str, float] = {}
    for qid, query in ds.queries.items():
        trace = stack.search(query, k=100)
        ranked = [h.doc_id for h in trace.final]
        rel = ds.qrels[qid]
        ndcg.append(ndcg_at_k(ranked, rel, 10))
        mrr.append(mrr_at_k(ranked, rel, 10))
        r10.append(recall_at_k(ranked, rel, 10))
        r100.append(recall_at_k(ranked, rel, 100))
        totals.append(trace.total_ms)
        for stage, ms in trace.timings_ms.items():
            stage_sums[stage] = stage_sums.get(stage, 0.0) + ms
    n = len(ds.queries)
    return Row(
        config=label or stack.name,
        ndcg10=_mean(ndcg), mrr10=_mean(mrr), recall10=_mean(r10), recall100=_mean(r100),
        p50_ms=percentile(totals, 50), p95_ms=percentile(totals, 95),
        stage_ms={s: v / n for s, v in stage_sums.items()},
    )


def complementarity(bm25, dense: DenseRetriever, ds: Dataset, k: int = 100) -> dict[str, int]:
    """Of all relevant documents, how many does each retriever find in its top k, alone or both?"""
    only_lex = only_dense = both = neither = 0
    for qid, query in ds.queries.items():
        lex = {h.doc_id for h in bm25.search(query, k)}
        den = {h.doc_id for h in dense.search(query, k)}
        for d in ds.qrels[qid]:
            a, b = d in lex, d in den
            both += a and b
            only_lex += a and not b
            only_dense += b and not a
            neither += not a and not b
    return {"both": both, "only_bm25": only_lex, "only_dense": only_dense, "neither": neither}


def hnsw_recall(dense: DenseRetriever, exact: DenseRetriever, ds: Dataset, k: int) -> float:
    """Share of the true k nearest neighbours that the HNSW index returns."""
    overlaps = []
    for query in ds.queries.values():
        vec = dense.embedder.embed_query(query)
        approx = {h.doc_id for h in dense.search_vector(vec, k)}
        truth = {h.doc_id for h in exact.search_vector(vec, k)}
        overlaps.append(len(approx & truth) / len(truth))
    return sum(overlaps) / len(overlaps)


def warm_up(stacks: list[SearchStack], ds: Dataset, n: int = 5) -> None:
    """First calls pay for model load, MPS kernel compile and cold Postgres pages."""
    queries = list(ds.queries.values())[:n]
    for stack in stacks:
        for q in queries:
            stack.search(q)


def run_ablation(components, ds: Dataset, settings: Settings = SETTINGS) -> dict:
    c = components
    docs, bm25, fts, dense, reranker = c.docs, c.bm25, c.pg_fts, c.dense, c.reranker
    S = lambda rs, rr=None, st=settings: SearchStack(rs, docs, rr, st)

    configs: list[tuple[str, SearchStack]] = [
        ("BM25", S([bm25])),
        ("Postgres FTS (ts_rank_cd)", S([fts])),
        ("Dense (pgvector HNSW)", S([dense])),
        ("Hybrid RRF: Postgres FTS + dense", S([fts, dense])),
        ("Hybrid RRF: BM25 + dense", S([bm25, dense])),
        ("BM25 → rerank", S([bm25], reranker)),
        ("Dense → rerank", S([dense], reranker)),
        ("Hybrid RRF: BM25 + dense → rerank", S([bm25, dense], reranker)),
    ]
    depth_sweep = [
        (f"Hybrid → rerank top {d}", S([bm25, dense], reranker, replace(settings, rerank_depth=d)))
        for d in (10, 25)
    ]  # depth 50 is the main hybrid → rerank row, reused below rather than run twice

    warm_up([s for _, s in configs + depth_sweep], ds)

    rows, sweep = [], []
    for label, stack in configs:
        t0 = time.perf_counter()
        rows.append(run_config(stack, ds, label))
        print(f"  {label:<40} nDCG@10 {rows[-1].ndcg10:.3f}  ({time.perf_counter() - t0:.0f}s)")
    for label, stack in depth_sweep:
        sweep.append(run_config(stack, ds, label))
        print(f"  {label:<40} nDCG@10 {sweep[-1].ndcg10:.3f}")
    sweep.append(replace(rows[-1], config=f"Hybrid → rerank top {settings.rerank_depth}"))

    exact = DenseRetriever(dense.conn, dense.embedder, settings, exact=True)
    return {
        "dataset": ds.name,
        "queries": len(ds.queries),
        "documents": len(docs),
        "settings": {
            "embed_model": settings.embed_model,
            "rerank_model": settings.rerank_model,
            "candidates_per_retriever": settings.candidates,
            "rerank_depth": settings.rerank_depth,
            "rrf_k": settings.rrf_k,
            "hnsw_ef_search": settings.hnsw_ef_search,
        },
        "machine": f"{platform.system()} {platform.machine()}, device={c.device}",
        "ablation": [asdict(r) for r in rows],
        "rerank_depth_sweep": [asdict(r) for r in sweep],
        "complementarity_top100": complementarity(bm25, dense, ds, settings.candidates),
        "hnsw_recall_at_100": hnsw_recall(dense, exact, ds, settings.candidates),
    }


def to_markdown(res: dict) -> str:
    def table(rows: list[dict], baseline: float | None = None) -> list[str]:
        out = [
            "| Configuration | nDCG@10 | Δ vs BM25 | MRR@10 | Recall@10 | Recall@100 | p50 ms | p95 ms |",
            "|---|---:|---:|---:|---:|---:|---:|---:|",
        ]
        for r in rows:
            delta = f"{r['ndcg10'] - baseline:+.3f}" if baseline is not None else ""
            out.append(
                f"| {r['config']} | {r['ndcg10']:.3f} | {delta} | {r['mrr10']:.3f} | {r['recall10']:.3f} "
                f"| {r['recall100']:.3f} | {r['p50_ms']:.1f} | {r['p95_ms']:.1f} |"
            )
        return out

    base = res["ablation"][0]["ndcg10"]
    s = res["settings"]
    comp = res["complementarity_top100"]
    total_rel = sum(comp.values())
    lines = [
        f"# Ablation: {res['dataset']}",
        "",
        ((f"The first {res['queries']} of {res['queries_total']} test queries"
          if res.get("queries_total", res["queries"]) > res["queries"] else f"{res['queries']} test queries")
         + f" over {res['documents']:,} documents. "
        f"Embedder `{s['embed_model']}`, reranker `{s['rerank_model']}`. "
        f"Each retriever returns {s['candidates_per_retriever']} candidates, RRF k={s['rrf_k']}, "
        f"the cross-encoder reads the top {s['rerank_depth']}. Measured on {res['machine']}."),
        "",
        "## Each stage alone and combined",
        "",
        *table(res["ablation"], base),
        "",
        "## Rerank depth: quality against latency",
        "",
        *table(res["rerank_depth_sweep"], base),
        "",
        "## Mean milliseconds per stage",
        "",
        "| Configuration | bm25 | pg_fts | dense | fusion | rerank |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for r in res["ablation"] + res["rerank_depth_sweep"]:
        cells = [f"{r['stage_ms'][k]:.1f}" if k in r["stage_ms"] else "" for k in
                 ["bm25", "pg_fts", "dense", "fusion", "rerank"]]
        lines.append(f"| {r['config']} | " + " | ".join(cells) + " |")
    lines += [
        "",
        "## Do the retrievers find different things?",
        "",
        (f"Of {total_rel} relevant (query, document) pairs, in each retriever's top "
        f"{s['candidates_per_retriever']}:"),
        "",
        "| Found by | Pairs | Share |",
        "|---|---:|---:|",
        *[f"| {k.replace('_', ' ')} | {v} | {v / total_rel:.1%} |" for k, v in comp.items()],
        "",
        (f"HNSW recall@{s['candidates_per_retriever']} against exact search: "
        f"{res['hnsw_recall_at_100']:.3f} (ef_search={s['hnsw_ef_search']})."),
        "",
    ]
    return "\n".join(lines)


def write_results(res: dict, settings: Settings = SETTINGS) -> None:
    settings.results_dir.mkdir(parents=True, exist_ok=True)
    settings.results_stem.with_suffix(".json").write_text(json.dumps(res, indent=2))
    settings.results_stem.with_suffix(".md").write_text(to_markdown(res))
