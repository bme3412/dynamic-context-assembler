# Text-to-SQL

One read-only SELECT over entities and edges, one retry on error, written by `claude-opus-5-5`. 31 questions; mean over questions.

**In rows** is the share of gold answers named somewhere in the query's result rows.

| Hops | Type | n | F1 | Precision | Recall | In rows |
|---:|---|---:|---:|---:|---:|---:|
| 1 | suppliers_of | 7 | 0.98 | 0.98 | 0.98 | 0.98 |
| 1 | customers_of_supplier | 7 | 1.00 | 1.00 | 1.00 | 1.00 |
| 1 | named_customers | 3 | 0.89 | 1.00 | 0.83 | 0.83 |
| 1 | sells_to | 3 | 1.00 | 1.00 | 1.00 | 1.00 |
| 1 | shared_supplier | 1 | 1.00 | 1.00 | 1.00 | 1.00 |
| 1 | subsidiary_both | 1 | 0.96 | 1.00 | 0.93 | 0.93 |
| 2 | competitor_uses_supplier | 3 | 1.00 | 1.00 | 1.00 | 1.00 |
| 2 | shared_supplier_competitors | 1 | 1.00 | 1.00 | 1.00 | 1.00 |
| 2 | sells_to_suppliers_foundry | 1 | 1.00 | 1.00 | 1.00 | 1.00 |
| 2 | competitor_subsidiary | 3 | 0.93 | 1.00 | 0.89 | 0.89 |
| 2 | supplier_customer_subsidiary | 1 | 1.00 | 1.00 | 1.00 | 1.00 |

| Hops | n | F1 | Precision | Recall | In rows |
|---:|---:|---:|---:|---:|---:|
| 1 | 22 | 0.98 | 0.99 | 0.97 | 0.97 |
| 2 | 9 | 0.98 | 1.00 | 0.96 | 0.96 |
| **all** | 31 | **0.98** | 1.00 | 0.97 | 0.97 |

Tokens per question: 2,837 in, 358 out. Latency p50: retrieval 0 ms, LLM 4,198 ms.

Queries that failed after the retry: 0; questions that needed the retry: 0.
