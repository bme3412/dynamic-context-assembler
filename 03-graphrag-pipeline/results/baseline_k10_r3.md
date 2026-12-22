# Hybrid RAG baseline (k = 10)

BM25 + bge-small dense, top 100 each, RRF, top 10 chunks to `gpt-4.1-mini`. 71 questions; mean over questions.

**In context** is the share of gold answers named somewhere in the retrieved chunks: an upper bound on what the model could have found. Where F1 is far below it, the model missed what it was given; where both are low, retrieval missed.

| Hops | Type | n | F1 | Precision | Recall | In context |
|---:|---|---:|---:|---:|---:|---:|
| 1 | board | 10 | 0.88 | 0.97 | 0.83 | 0.94 |
| 1 | officer | 5 | 1.00 | 1.00 | 1.00 | 1.00 |
| 1 | lookup_consultant | 6 | 1.00 | 1.00 | 1.00 | 1.00 |
| 1 | lookup_solicitor | 4 | 1.00 | 1.00 | 1.00 | 1.00 |
| 2 | shared_director | 10 | 0.59 | 0.61 | 0.62 | 0.62 |
| 2 | officer_on_board | 6 | 0.84 | 0.79 | 1.00 | 1.00 |
| 2 | subsidiary | 10 | 0.97 | 0.95 | 1.00 | 1.00 |
| 3 | director_elsewhere_subsidiary | 10 | 0.17 | 0.20 | 0.15 | 0.70 |
| 3 | competitor_director_elsewhere | 6 | 0.00 | 0.00 | 0.00 | 0.00 |
| 3 | competitor_shared_director | 4 | 0.12 | 0.25 | 0.08 | 0.08 |

| Hops | n | F1 | Precision | Recall | In context |
|---:|---:|---:|---:|---:|---:|
| 1 | 25 | 0.95 | 0.99 | 0.93 | 0.97 |
| 2 | 26 | 0.80 | 0.78 | 0.85 | 0.85 |
| 3 | 20 | 0.11 | 0.15 | 0.09 | 0.37 |
| **all** | 71 | **0.66** | 0.68 | 0.67 | 0.76 |

Tokens per question: 4,497 in, 194 out. Latency p50: retrieval 121 ms, LLM 3,543 ms.
