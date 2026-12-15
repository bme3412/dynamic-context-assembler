# 02 · Hybrid Reranking Search Stack

> A retrieval engine combining BM25, dense pgvector search, and a cross-encoder reranker.

**Shows:** you build retrieval that actually finds things in production.

## What it does

```
            ┌─► BM25 (in-memory, Okapi)       top 100 ─┐
query ──────┤                                          ├─► RRF fusion ─► cross-encoder ─► top k
            └─► bge-small → pgvector HNSW     top 100 ─┘     top 100       reads top 50
```

- **Lexical** catches exact terms, gene names, drug names and rare words.
- **Dense** catches paraphrase: "heart attack" finds "myocardial infarction".
- **Reciprocal rank fusion** merges the two lists by rank, so BM25's unbounded scores and cosine similarities never have to be put on one scale.
- **The cross-encoder** reads the query and each candidate together and reorders the shortlist. It is the most accurate stage and the most expensive, which is why it only sees what the first two found.

Every search returns a trace with each stage's ranked list and its wall-clock time, so you can see where a result came from and what each stage cost.

## Results

SciFact test set: 300 claims over 5,183 abstracts. Full tables, including mean time per stage, are in [`results/ablation.md`](results/ablation.md).

| Configuration | nDCG@10 | Recall@10 | Recall@100 | p50 ms |
|---|---:|---:|---:|---:|
| BM25 | 0.676 | 0.799 | 0.926 | 6 |
| Postgres FTS (`ts_rank_cd`) | 0.410 | 0.532 | 0.762 | 46 |
| Dense (bge-small, pgvector HNSW) | 0.706 | 0.830 | 0.943 | 33 |
| **Hybrid RRF: BM25 + dense** | **0.720** | **0.861** | **0.963** | 50 |
| Hybrid RRF: Postgres FTS + dense | 0.588 | 0.722 | 0.945 | 79 |
| BM25 → rerank top 50 | 0.682 | 0.801 | 0.926 | 2,495 |
| Dense → rerank top 50 | 0.693 | 0.815 | 0.943 | 2,409 |
| Hybrid → rerank top 50 | 0.691 | 0.824 | 0.963 | 2,590 |
| Hybrid → rerank top 10 | 0.713 | 0.861 | 0.963 | 592 |

What the numbers say:

1. **Hybrid wins.** BM25 + dense through RRF beats either retriever alone on every metric, at 50 ms. The two retrievers mostly agree: of 339 relevant (query, abstract) pairs, both find 90% in their top 100, BM25 alone finds 10 more pairs, dense alone 16 more. Fusion collects both kinds of extra.
2. **The reranker made the best pipeline worse.** On top of hybrid it lowers nDCG@10 from 0.720 to 0.691 and costs 50× the latency. This MiniLM model was trained on MS MARCO web questions ("how many people live in berlin"), and SciFact queries are scientific claims ("vitamin D deficiency increases fracture risk"). On top of BM25 alone it helps a little (+0.006), in line with BEIR's published BM25 + cross-encoder result. The less the reranker is allowed to reorder, the less it costs: top 10 is the least bad. A reranker has to be evaluated on your own domain before it ships, and a cross-encoder fine-tuned on scientific or biomedical claims is the next experiment.
3. **Postgres full-text search is not BM25.** `ts_rank_cd` scores 0.41 against BM25's 0.68 on the same tokens. It has no inverse document frequency, so "increase" counts as much as "osteoporosis". Fused with dense, it *drags dense down* (0.706 → 0.588): RRF trusts both lists equally, so a weak list costs you. For lexical search inside Postgres, use a real BM25 extension (`pg_search`, `pg_textsearch`) or keep BM25 outside the database.
4. **HNSW costs nothing in quality here.** Recall@100 against exact search is 1.000 with `ef_search=200`. At 5k rows the index is not the bottleneck; at millions, `ef_search` becomes a recall/latency dial worth sweeping.
5. **The scores are sane.** BM25 at 0.676 and bge-small at 0.706 match published SciFact baselines (0.665 and ≈0.71), which is evidence the harness measures correctly.

Latency was measured on an 8-core M1 CPU while Chrome was using about as much CPU as the eval, so absolute numbers run high; the ratios between stages are the useful part. The cross-encoder costs about 50 ms per passage on this CPU; a GPU or an ONNX/quantised build would cut it by 10× or more.

## Front end

A Next.js page in the same style as project 01, over a small FastAPI app:

1. **Query:** pick one of the 300 labelled SciFact claims or type your own.
2. **Pipeline:** BM25, dense, hybrid or Postgres FTS, and the cross-encoder off or reading the top 10, 25 or 50.
3. **Top 10 results:** each with its rank in every earlier stage (BM25 #16 · Dense #1 · RRF #2 · ↓ after rerank), the query words BM25 matched highlighted, and the score against the labels. Labelled abstracts that missed the top 10 are listed with where each stage ranked them.
4. **What each stage found:** every stage's top 10 side by side; hover a title to find it in the other lists.
5. **Where the time goes:** one bar split by stage.

`/benchmark` draws the ablation from `results/ablation.json`. The page opens on claim 1279, where dense ranks the right abstract #1, BM25 #16, fusion #2, and the reranker drops it to #18. Every finding in the results shows up in one search.

```bash
uv run uvicorn apps.api.main:app --port 8002     # loads both models and warms up, ~20 s
(cd apps/web && npm install && npm run dev)       # http://localhost:3002
```

## Running it

Needs Postgres with pgvector and Python 3.11+ with [uv](https://docs.astral.sh/uv/).

```bash
cp .env.example .env              # DATABASE_URL
uv sync --extra dev

uv run hybrid-search ingest       # download SciFact, embed 5,183 abstracts, load Postgres (~5 min on CPU)
uv run hybrid-search search "Vitamin D deficiency increases the risk of fractures"
uv run hybrid-search search "..." --mode bm25 --no-rerank     # modes: bm25, pg_fts, dense, hybrid
uv run hybrid-search eval         # full ablation → results/ablation.md (~30 min on an M1 CPU)
uv run hybrid-search eval --limit 20                          # quick check

uv run pytest                     # unit tests; integration tests run too once the corpus is ingested
```

`search` prints where each final hit ranked in every earlier stage:

```
 2. [275294] Environmental factors that influence the cutaneous production of vitamin D
    score 4.757   bm25#1  dense#31  fusion#12
```

### Postgres with pgvector

Either the shared container (`docker compose -f ../docker-compose.yml up -d`, port 5433), or build pgvector into a Homebrew Postgres:

```bash
git clone --depth 1 --branch v0.8.1 https://github.com/pgvector/pgvector.git
cd pgvector && PG_CONFIG=/opt/homebrew/opt/postgresql@15/bin/pg_config make && make install
createdb hybrid_search
```

## Design

| Decision | Why |
|---|---|
| One Postgres table: text, generated `tsvector`, `vector(384)` | Both indexes live next to the rows; no sync job between a search engine and a vector store. |
| BM25 in memory with `rank-bm25`, *and* Postgres full-text search | `ts_rank_cd` is not BM25: no IDF and no length normalisation. Both are in the ablation so the gap is measured, not assumed. |
| Postgres FTS query built as OR, not AND | `plainto_tsquery` ANDs every term, which matches almost nothing for a sentence-long query. |
| `BAAI/bge-small-en-v1.5`, query instruction prefix only | Small enough to embed on a CPU; bge was trained with the prefix on queries and not on passages. |
| HNSW (`m=16, ef_construction=64`), `ef_search=200` | `ef_search` below the requested `LIMIT` silently returns fewer rows. The eval measures HNSW recall against exact search. |
| RRF with k=60, 100 candidates per retriever | Rank-based, no score normalisation, no tuning. k=60 is the value from Cormack et al. (2009). |
| `cross-encoder/ms-marco-MiniLM-L-6-v2` over the top 50 | The depth sweep in the results shows the quality and latency at 10, 25 and 50. |
| One passage per abstract (title + body) | SciFact abstracts fit in the 512-token window of both models, and the labels are per abstract. A corpus of long documents would need chunking and max-over-chunks scoring. |

## Layout

```
apps/api/main.py  FastAPI: /api/meta, /api/search, /api/benchmark
apps/web/         Next.js front end (styles shared with 01-context-assembler)
src/hybrid_search/
  service.py      what the API serves: one search with every stage, labels and timings
  pipeline.py     SearchStack: retrievers → RRF → rerank, with a per-stage trace
  lexical.py      BM25Retriever (rank-bm25), PostgresFTSRetriever (ts_rank_cd)
  dense.py        Embedder (bge-small), DenseRetriever (pgvector HNSW, or exact)
  fusion.py       reciprocal rank fusion
  rerank.py       cross-encoder
  models.py       align_weights: the macOS fix described under Gotchas
  metrics.py      recall@k, MRR@10, nDCG@10, percentiles
  evaluate.py     the ablation, depth sweep, retriever overlap and HNSW recall
  db.py           schema, COPY ingest, GIN + HNSW indexes
  data.py         BEIR datasets from the Hugging Face mirror
  cli.py          ingest | search | eval
results/          ablation.md and ablation.json from the last full eval
```

## Gotchas

**The cross-encoder returned NaN, then crashed with SIGBUS, on macOS 14.4.** The first eval showed reranking *lowering* nDCG@10 by 0.12, the opposite of published results. Scoring a single obvious pair gave `[nan nan]`, and a smaller test crashed with exit code 138 (SIGBUS). The macOS crash report put the fault in Apple's Accelerate BLAS (`cblas_sgemv`), called from torch's `linear`, at an address that was not 4-byte aligned. Cause: safetensors weights are memory-mapped, and every tensor in this model's file starts 2 bytes off a 4-byte boundary. Accelerate's SIMD kernels misread misaligned float32 data. `models.align_weights` copies the weights into fresh aligned memory after load, and two tests guard it. The bge embedder's file happens to be aligned, so dense retrieval was never affected. Pinning older torch and transformers versions did *not* help; it is the file layout plus the OS's BLAS, not a library version.

**Torch's MPS backend** crashes on macOS 14.4 (torch 2.15 calls a Metal API that macOS 15 added), so both models run on the CPU by default. Set `HYBRID_SEARCH_DEVICE=mps` or `cuda` elsewhere.

**38 of SciFact's 5,183 abstracts are cut off mid-sentence** ("For a 170-n...") in the BEIR release itself, not by this code.

**The BEIR download host** (`public.ukp.informatik.tu-darmstadt.de`) refused TLS connections, so `data.py` reads the same files from the `BeIR/*` Hugging Face datasets.
