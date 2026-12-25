# Hybrid RAG baseline (k = 10)

BM25 + bge-small dense, top 100 each, RRF, top 10 chunks to `claude-opus-5-5`. 31 questions; mean over questions.

**In context** is the share of gold answers named somewhere in the retrieved chunks: an upper bound on what the model could have found. Where F1 is far below it, the model missed what it was given; where both are low, retrieval missed.

| Hops | Type | n | F1 | Precision | Recall | In context |
|---:|---|---:|---:|---:|---:|---:|
| 1 | suppliers_of | 7 | 0.76 | 0.81 | 0.74 | 0.87 |
| 1 | customers_of_supplier | 7 | 0.57 | 0.86 | 0.44 | 0.17 |
| 1 | named_customers | 3 | 0.33 | 0.33 | 0.33 | 0.50 |
| 1 | sells_to | 3 | 0.77 | 1.00 | 0.67 | 0.31 |
| 1 | shared_supplier | 1 | 1.00 | 1.00 | 1.00 | 1.00 |
| 1 | subsidiary_both | 1 | 0.67 | 1.00 | 0.50 | 0.64 |
| 2 | competitor_uses_supplier | 3 | 0.49 | 1.00 | 0.33 | 1.00 |
| 2 | shared_supplier_competitors | 1 | 0.00 | 0.00 | 0.00 | 1.00 |
| 2 | sells_to_suppliers_foundry | 1 | 0.00 | 0.00 | 0.00 | 0.00 |
| 2 | competitor_subsidiary | 3 | 0.00 | 0.00 | 0.00 | 1.00 |
| 2 | supplier_customer_subsidiary | 1 | 0.00 | 0.00 | 0.00 | 0.00 |

| Hops | n | F1 | Precision | Recall | In context |
|---:|---:|---:|---:|---:|---:|
| 1 | 22 | 0.65 | 0.80 | 0.58 | 0.51 |
| 2 | 9 | 0.16 | 0.33 | 0.11 | 0.78 |
| **all** | 31 | **0.51** | 0.67 | 0.44 | 0.59 |

Tokens per question: 7,741 in, 320 out. Latency p50: retrieval 124 ms, LLM 3,352 ms.
