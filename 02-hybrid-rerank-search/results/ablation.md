# Ablation: scifact

300 test queries over 5,183 documents. Embedder `BAAI/bge-small-en-v1.5`, reranker `cross-encoder/ms-marco-MiniLM-L-6-v2`. Each retriever returns 100 candidates, RRF k=60, the cross-encoder reads the top 50. Measured on Darwin arm64, device=cpu.

## Each stage alone and combined

| Configuration | nDCG@10 | Δ vs BM25 | MRR@10 | Recall@10 | Recall@100 | p50 ms | p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| BM25 | 0.676 | +0.000 | 0.642 | 0.799 | 0.926 | 5.9 | 11.3 |
| Postgres FTS (ts_rank_cd) | 0.410 | -0.266 | 0.381 | 0.532 | 0.762 | 45.9 | 122.8 |
| Dense (pgvector HNSW) | 0.706 | +0.030 | 0.673 | 0.830 | 0.943 | 33.4 | 49.6 |
| Hybrid RRF: Postgres FTS + dense | 0.588 | -0.088 | 0.555 | 0.722 | 0.945 | 78.6 | 167.1 |
| Hybrid RRF: BM25 + dense | 0.720 | +0.044 | 0.682 | 0.861 | 0.963 | 50.1 | 62.8 |
| BM25 → rerank | 0.682 | +0.006 | 0.652 | 0.801 | 0.926 | 2494.6 | 3408.2 |
| Dense → rerank | 0.693 | +0.017 | 0.662 | 0.815 | 0.943 | 2409.2 | 2843.0 |
| Hybrid RRF: BM25 + dense → rerank | 0.691 | +0.015 | 0.657 | 0.824 | 0.963 | 2589.6 | 3444.0 |

## Rerank depth: quality against latency

| Configuration | nDCG@10 | Δ vs BM25 | MRR@10 | Recall@10 | Recall@100 | p50 ms | p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| Hybrid → rerank top 10 | 0.713 | +0.037 | 0.673 | 0.861 | 0.963 | 591.7 | 855.4 |
| Hybrid → rerank top 25 | 0.697 | +0.021 | 0.662 | 0.834 | 0.963 | 1381.2 | 1529.1 |
| Hybrid → rerank top 50 | 0.691 | +0.015 | 0.657 | 0.824 | 0.963 | 2589.6 | 3444.0 |

## Mean milliseconds per stage

| Configuration | bm25 | pg_fts | dense | fusion | rerank |
|---|---:|---:|---:|---:|---:|
| BM25 | 6.4 |  |  |  |  |
| Postgres FTS (ts_rank_cd) |  | 53.8 |  |  |  |
| Dense (pgvector HNSW) |  |  | 36.6 |  |  |
| Hybrid RRF: Postgres FTS + dense |  | 49.1 | 39.7 | 0.1 |  |
| Hybrid RRF: BM25 + dense | 9.5 |  | 42.3 | 0.1 |  |
| BM25 → rerank | 14.3 |  |  |  | 2562.6 |
| Dense → rerank |  |  | 61.2 |  | 2399.1 |
| Hybrid RRF: BM25 + dense → rerank | 14.5 |  | 65.7 | 0.1 | 2606.5 |
| Hybrid → rerank top 10 | 10.4 |  | 57.4 | 0.1 | 539.2 |
| Hybrid → rerank top 25 | 9.5 |  | 53.0 | 0.1 | 1321.8 |
| Hybrid → rerank top 50 | 14.5 |  | 65.7 | 0.1 | 2606.5 |

## Do the retrievers find different things?

Of 339 relevant (query, document) pairs, in each retriever's top 100:

| Found by | Pairs | Share |
|---|---:|---:|
| both | 305 | 90.0% |
| only bm25 | 10 | 2.9% |
| only dense | 16 | 4.7% |
| neither | 8 | 2.4% |

HNSW recall@100 against exact search: 1.000 (ef_search=200).
