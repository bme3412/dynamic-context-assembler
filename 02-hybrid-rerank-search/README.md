# 02 · Hybrid Reranking Search Stack

> A retrieval engine combining BM25, dense pgvector search, and a cross-encoder reranker.

**Shows:** you build retrieval that actually finds things in production.

## What it does

```
query ─┬─► BM25 (lexical)      ─┐
       └─► pgvector (semantic) ─┴─► fuse (RRF) ─► cross-encoder rerank ─► top k
```

Lexical search catches exact terms, IDs and rare words. Dense search catches paraphrase. Fusion merges the two candidate lists, and the cross-encoder reorders the merged shortlist by reading query and passage together.

## Design sketch

- **Storage:** one Postgres table in the `hybrid_search` schema with the chunk text, a `tsvector` column and a `vector` column.
- **Lexical:** start with Postgres full-text search; compare against `rank-bm25` in memory, since Postgres `ts_rank` is not true BM25.
- **Dense:** sentence-transformers embeddings, HNSW index in pgvector.
- **Fusion:** reciprocal rank fusion, so the two score scales never need to be normalized.
- **Rerank:** a cross-encoder over the top ~50 fused candidates.

## Milestones

- [ ] Pick an eval set with relevance labels (a BEIR subset such as SciFact or NFCorpus)
- [ ] Ingest: chunk, embed, write to Postgres
- [ ] BM25-only retrieval and baseline metrics
- [ ] Dense-only retrieval and baseline metrics
- [ ] RRF fusion
- [ ] Cross-encoder rerank
- [ ] Eval harness: recall@k, MRR, nDCG@10, latency per stage
- [ ] Ablation table: each stage alone and combined

## Done when

The ablation table shows what each stage adds in quality and costs in latency, measured on labelled data.

## Setup

```bash
docker compose -f ../docker-compose.yml up -d
uv sync --extra dev
```
