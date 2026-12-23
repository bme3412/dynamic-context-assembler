# Hybrid RAG baseline (k = 10)

BM25 + bge-small dense, top 100 each, RRF, top 10 chunks to `gpt-4.1-mini`. 22 questions; mean over questions.

**In context** is the share of gold answers named somewhere in the retrieved chunks: an upper bound on what the model could have found. Where F1 is far below it, the model missed what it was given; where both are low, retrieval missed.

| Hops | Type | n | F1 | Precision | Recall | In context |
|---:|---|---:|---:|---:|---:|---:|
| 1 | suppliers_of | 2 | 0.50 | 0.50 | 0.50 | 0.50 |
| 1 | customers_of_supplier | 3 | 0.71 | 0.72 | 0.83 | 0.17 |
| 1 | named_customers | 3 | 0.67 | 0.67 | 0.67 | 0.67 |
| 1 | sells_to | 3 | 0.33 | 0.33 | 0.33 | 0.17 |
| 1 | shared_supplier | 2 | 0.53 | 0.62 | 0.46 | 1.00 |
| 1 | subsidiary_both | 1 | 0.56 | 1.00 | 0.39 | 0.50 |
| 2 | competitor_uses_supplier | 3 | 0.10 | 0.07 | 0.17 | 1.00 |
| 2 | sells_to_suppliers_foundry | 1 | 0.00 | 0.00 | 0.00 | 0.00 |
| 2 | competitor_subsidiary | 3 | 0.22 | 0.33 | 0.17 | 1.00 |
| 2 | supplier_customer_subsidiary | 1 | 0.00 | 0.00 | 0.00 | 0.00 |

| Hops | n | F1 | Precision | Recall | In context |
|---:|---:|---:|---:|---:|---:|
| 1 | 14 | 0.55 | 0.60 | 0.56 | 0.46 |
| 2 | 8 | 0.12 | 0.15 | 0.12 | 0.75 |
| **all** | 22 | **0.40** | 0.44 | 0.40 | 0.57 |

Tokens per question: 4,361 in, 183 out. Latency p50: retrieval 132 ms, LLM 2,785 ms.

