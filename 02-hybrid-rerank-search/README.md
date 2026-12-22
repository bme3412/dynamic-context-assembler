# 02 · Hybrid Reranking Search Stack

> A retrieval engine combining BM25, dense pgvector search, and a cross-encoder reranker.

**Shows:** you build retrieval that actually finds things in production.

## What it does

```
            ┌─► BM25 (in-memory, Okapi)       top 100 ─┐
query ──────┤                                          ├─► RRF fusion ─► cross-encoder ─► top k
            └─► bge-small → pgvector HNSW     top 100 ─┘     top 100       reads top 50
```

- **Lexical** catches exact terms, ticker symbols, form numbers and rare words.
- **Dense** catches paraphrase: "pay down my mortgage early" finds "make extra principal payments".
- **Reciprocal rank fusion** merges the two lists by rank, so BM25's unbounded scores and cosine similarities never have to be put on one scale.
- **The cross-encoder** reads the query and each candidate together and reorders the shortlist. It is the most accurate stage and the most expensive, which is why it only sees what the first two found.

Every search returns a trace with each stage's ranked list and its wall-clock time, so you can see where a result came from and what each stage cost.

## Results

Measured on two public BEIR datasets with relevance labels, chosen because they behave differently:

- **FiQA** (the default): 57,638 answers from investing and personal-finance forums on StackExchange and Reddit, with real user questions. The first 200 of the 648 test questions, because the cross-encoder runs take hours on a laptop CPU.
- **SciFact:** 5,183 scientific abstracts, all 300 test claims.

Full tables, including mean time per stage, are in [`results/ablation_fiqa.md`](results/ablation_fiqa.md) and [`results/ablation_scifact.md`](results/ablation_scifact.md).

| Configuration | FiQA nDCG@10 | SciFact nDCG@10 | FiQA p50 ms |
|---|---:|---:|---:|
| BM25 | 0.232 | 0.676 | 61 |
| Postgres FTS (`ts_rank_cd`) | 0.019 | 0.410 | 289 |
| Dense (bge-small, pgvector HNSW) | **0.369** | 0.706 | 66 |
| Hybrid RRF: BM25 + dense | 0.331 | **0.720** | 83 |
| Hybrid RRF: Postgres FTS + dense | 0.188 | 0.588 | 253 |
| BM25 → rerank top 50 | 0.315 | 0.682 | 2,431 |
| Dense → rerank top 50 | 0.355 | 0.693 | 2,463 |
| Hybrid → rerank top 50 | 0.344 | 0.691 | 2,624 |
| Hybrid → rerank top 10 | 0.346 | 0.713 | 645 |

What the numbers say:

1. **The best pipeline depends on the data.** On SciFact, BM25 and dense are close (0.676 and 0.706) and fusing them wins (0.720). On FiQA, dense is far ahead (0.369 against 0.232): forum questions rarely use the same words as the answers to them. Fusing in the weaker BM25 list *lowers* dense from 0.369 to 0.331, because RRF trusts both lists equally. Hybrid is not free. Weighted RRF, or routing by query type, is the next experiment.
2. **The reranker never beat the best configuration without it, on either dataset, at 30–50× the latency.** Its effect depends on what it reranks. On FiQA it lifts BM25 by 0.083, a 36% gain that matches BEIR's published BM25 + cross-encoder result, adds 0.013 on hybrid, and costs 0.014 on dense. On SciFact it lowers hybrid from 0.720 to 0.691. This MiniLM model was trained on MS MARCO web questions. A small general-purpose reranker over a strong dense retriever adds little. Measure it on your own data before paying for it.
3. **Reranking deeper does not help.** On both datasets the top 10 scores as well as the top 50 or better, for a fifth of the cost: the cross-encoder costs about 50 ms per candidate on this CPU.
4. **Postgres full-text search is not BM25.** `ts_rank_cd` has no inverse document frequency, so "money" counts as much as "amortization". It scores 0.019 against BM25's 0.232 on FiQA, and 0.410 against 0.676 on SciFact, and drags dense down when fused with it. For lexical search inside Postgres, use a real BM25 extension (`pg_search`, `pg_textsearch`) or keep BM25 outside the database.
5. **HNSW starts to cost something at scale.** With `ef_search=200` it returns 100% of the true 100 nearest neighbours on SciFact's 5,183 rows and 96.8% on FiQA's 57,638. At millions of rows, `ef_search` becomes a recall/latency dial worth sweeping.
6. **The harness agrees with published numbers.** BM25 0.676 and bge-small 0.706 on SciFact against 0.665 and 0.713 published; on FiQA, BM25 0.232 and bge-small 0.369 on the 200-question subset, against 0.236 and 0.403 on the full set. An interrupted run over all 648 FiQA questions, stopped once the reranking began, measured BM25 0.246 and dense 0.399, close to the published values.

Latency was measured on an 8-core M1 CPU with 8 GB of memory, shared with other apps, so absolute times run high; compare them with each other. A GPU or an ONNX/quantised cross-encoder would cut reranking time by 10× or more.

## Front end

A Next.js page in the same style as project 01, over a small FastAPI app:

1. **Query:** pick one of the labelled sample questions (648 for FiQA, 300 claims for SciFact) or type your own.
2. **Pipeline:** BM25, dense, hybrid or Postgres FTS, and the cross-encoder off or reading the top 10, 25 or 50.
3. **Top 10 results:** each with its rank in every earlier stage (BM25 – · Dense #13 · RRF #40 · ↑ 39 after rerank), the query words BM25 matched highlighted, and the score against the labels. Labelled documents that missed the top 10 are listed with where each stage ranked them.
4. **What each stage found:** every stage's top 10 side by side; hover a title to find it in the other lists.
5. **Where the time goes:** one bar split by stage.

`/benchmark` draws the ablation from `results/ablation_<dataset>.json`, and its findings are computed from those numbers, so they hold for whichever dataset is loaded. All wording on both pages ("questions"/"answers" or "claims"/"abstracts") comes from the dataset description in `service.py`. FiQA answers have no titles, so each is headed by its opening words.

On FiQA the page opens on "Why diversify stocks/investments?": BM25 finds none of its labelled answers, dense finds some, fusion does better than either (nDCG@10 0.246), and the reranker puts a labelled answer at #1 (0.503). On SciFact it opens on claim 1279, where dense ranks the right abstract #1, BM25 #16 and fusion #2, and the reranker drops it to #18.

```bash
HYBRID_SEARCH_DATASET=fiqa uv run uvicorn apps.api.main:app --port 8002   # or scifact; loads models and warms up
(cd apps/web && npm install && npm run dev)       # http://localhost:3002
```

## Running it

Needs Postgres with pgvector and Python 3.11+ with [uv](https://docs.astral.sh/uv/).

```bash
cp .env.example .env              # DATABASE_URL
uv sync --extra dev

uv run hybrid-search ingest --dataset fiqa       # 57,638 answers: ~40 min to embed on an M1 CPU
uv run hybrid-search ingest --dataset scifact    # 5,183 abstracts: ~5 min
uv run hybrid-search search "Should I pay off my mortgage or invest?"
uv run hybrid-search search "..." --mode bm25 --no-rerank     # modes: bm25, pg_fts, dense, hybrid
uv run hybrid-search eval --dataset fiqa --limit 200          # → results/ablation_fiqa.md (~40 min)
uv run hybrid-search eval --dataset scifact                   # all 300 claims (~60 min)

uv run pytest                     # unit tests; integration tests run too once the corpus is ingested
```

Each dataset gets its own table (`hybrid_search.passages_<dataset>`) and results file. `--dataset` or `HYBRID_SEARCH_DATASET` (default `fiqa`) picks one.

`search` prints where each final hit ranked in every earlier stage:

```
 2. [275294] Environmental factors that influence the cutaneous production of vitamin D
    score 4.757   bm25#1  dense#31  fusion#12
```

### Postgres with pgvector

Either the shared container (`docker compose -f ../docker-compose.yml up -d`, port 5435), or build pgvector into a Homebrew Postgres:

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
| One passage per document (title + body) | The labels are per document. Most fit the 512-token window of both models; the longest FiQA answers (up to ~900 tokens) are truncated. A corpus of long documents would need chunking and max-over-chunks scoring. |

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
results/          ablation_<dataset>.md and .json from the last eval of each dataset
```

## Gotchas

**The cross-encoder returned NaN, then crashed with SIGBUS, on macOS 14.4.** The first eval showed reranking *lowering* nDCG@10 by 0.12, the opposite of published results. Scoring a single obvious pair gave `[nan nan]`, and a smaller test crashed with exit code 138 (SIGBUS). The macOS crash report put the fault in Apple's Accelerate BLAS (`cblas_sgemv`), called from torch's `linear`, at an address that was not 4-byte aligned. Cause: safetensors weights are memory-mapped, and every tensor in this model's file starts 2 bytes off a 4-byte boundary. Accelerate's SIMD kernels misread misaligned float32 data. `models.align_weights` copies the weights into fresh aligned memory after load, and two tests guard it. The bge embedder's file happens to be aligned, so dense retrieval was never affected. Pinning older torch and transformers versions did *not* help; it is the file layout plus the OS's BLAS, not a library version.

**Torch's MPS backend** crashes on macOS 14.4 (torch 2.15 calls a Metal API that macOS 15 added), so both models run on the CPU by default. Set `HYBRID_SEARCH_DEVICE=mps` or `cuda` elsewhere.

**38 of SciFact's 5,183 abstracts are cut off mid-sentence** ("For a 170-n...") in the BEIR release itself, not by this code.

**Some FiQA answers are stored CSV-escaped** (wrapped in quotes, with `""` inside). The page unescapes them for display; the index uses the text as published.

**The BEIR download host** (`public.ukp.informatik.tu-darmstadt.de`) refused TLS connections, so `data.py` reads the same files from the `BeIR/*` Hugging Face datasets.
