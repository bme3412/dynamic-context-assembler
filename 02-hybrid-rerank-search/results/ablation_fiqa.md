# Ablation: fiqa

The first 200 of 648 test queries over 57,638 documents. Embedder `BAAI/bge-small-en-v1.5`, reranker `cross-encoder/ms-marco-MiniLM-L-6-v2`. Each retriever returns 100 candidates, RRF k=60, the cross-encoder reads the top 50. Measured on Darwin arm64, device=cpu.

## Each stage alone and combined

| Configuration | nDCG@10 | Δ vs BM25 | MRR@10 | Recall@10 | Recall@100 | p50 ms | p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| BM25 | 0.232 | +0.000 | 0.287 | 0.288 | 0.522 | 61.1 | 124.2 |
| Postgres FTS (ts_rank_cd) | 0.019 | -0.213 | 0.032 | 0.024 | 0.147 | 288.5 | 1884.0 |
| Dense (pgvector HNSW) | 0.369 | +0.137 | 0.435 | 0.433 | 0.647 | 66.4 | 198.2 |
| Hybrid RRF: Postgres FTS + dense | 0.188 | -0.044 | 0.199 | 0.319 | 0.577 | 253.3 | 644.0 |
| Hybrid RRF: BM25 + dense | 0.331 | +0.098 | 0.396 | 0.406 | 0.645 | 83.0 | 129.1 |
| BM25 → rerank | 0.315 | +0.083 | 0.396 | 0.360 | 0.522 | 2430.5 | 2905.7 |
| Dense → rerank | 0.355 | +0.122 | 0.409 | 0.430 | 0.647 | 2462.6 | 3629.7 |
| Hybrid RRF: BM25 + dense → rerank | 0.344 | +0.111 | 0.399 | 0.423 | 0.645 | 2624.3 | 3956.2 |

## Rerank depth: quality against latency

| Configuration | nDCG@10 | Δ vs BM25 | MRR@10 | Recall@10 | Recall@100 | p50 ms | p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| Hybrid → rerank top 10 | 0.346 | +0.114 | 0.415 | 0.406 | 0.645 | 644.5 | 1255.0 |
| Hybrid → rerank top 25 | 0.345 | +0.113 | 0.402 | 0.419 | 0.645 | 1394.3 | 2066.2 |
| Hybrid → rerank top 50 | 0.344 | +0.111 | 0.399 | 0.423 | 0.645 | 2624.3 | 3956.2 |

## Mean milliseconds per stage

| Configuration | bm25 | pg_fts | dense | fusion | rerank |
|---|---:|---:|---:|---:|---:|
| BM25 | 67.5 |  |  |  |  |
| Postgres FTS (ts_rank_cd) |  | 506.3 |  |  |  |
| Dense (pgvector HNSW) |  |  | 92.6 |  |  |
| Hybrid RRF: Postgres FTS + dense |  | 268.6 | 61.1 | 0.1 |  |
| Hybrid RRF: BM25 + dense | 59.0 |  | 29.5 | 0.1 |  |
| BM25 → rerank | 83.5 |  |  |  | 2399.7 |
| Dense → rerank |  |  | 140.2 |  | 2494.3 |
| Hybrid RRF: BM25 + dense → rerank | 98.6 |  | 171.5 | 0.2 | 2540.3 |
| Hybrid → rerank top 10 | 81.8 |  | 126.8 | 0.2 | 515.3 |
| Hybrid → rerank top 25 | 71.6 |  | 126.1 | 0.2 | 1273.6 |
| Hybrid → rerank top 50 | 98.6 |  | 171.5 | 0.2 | 2540.3 |

## Do the retrievers find different things?

Of 534 relevant (query, document) pairs, in each retriever's top 100:

| Found by | Pairs | Share |
|---|---:|---:|
| both | 234 | 43.8% |
| only bm25 | 27 | 5.1% |
| only dense | 111 | 20.8% |
| neither | 162 | 30.3% |

HNSW recall@100 against exact search: 0.968 (ef_search=200).
