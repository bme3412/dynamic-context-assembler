# Text-to-SQL

One read-only SELECT over entities and edges, one retry on error, written by `claude-opus-5-5`. 22 questions; mean over questions.

**In rows** is the share of gold answers named somewhere in the query's result rows.

| Hops | Type | n | F1 | Precision | Recall | In rows |
|---:|---|---:|---:|---:|---:|---:|
| 1 | suppliers_of | 2 | 0.50 | 0.50 | 0.50 | 0.50 |
| 1 | customers_of_supplier | 3 | 1.00 | 1.00 | 1.00 | 1.00 |
| 1 | named_customers | 3 | 1.00 | 1.00 | 1.00 | 1.00 |
| 1 | sells_to | 3 | 1.00 | 1.00 | 1.00 | 1.00 |
| 1 | shared_supplier | 2 | 1.00 | 1.00 | 1.00 | 1.00 |
| 1 | subsidiary_both | 1 | 1.00 | 1.00 | 1.00 | 1.00 |
| 2 | competitor_uses_supplier | 3 | 1.00 | 1.00 | 1.00 | 1.00 |
| 2 | sells_to_suppliers_foundry | 1 | 1.00 | 1.00 | 1.00 | 1.00 |
| 2 | competitor_subsidiary | 3 | 0.89 | 1.00 | 0.83 | 0.83 |
| 2 | supplier_customer_subsidiary | 1 | 1.00 | 1.00 | 1.00 | 1.00 |

| Hops | n | F1 | Precision | Recall | In rows |
|---:|---:|---:|---:|---:|---:|
| 1 | 14 | 0.93 | 0.93 | 0.93 | 0.93 |
| 2 | 8 | 0.96 | 1.00 | 0.94 | 0.94 |
| **all** | 22 | **0.94** | 0.95 | 0.93 | 0.93 |

Tokens per question: 2,833 in, 295 out. Latency p50: retrieval 0 ms, LLM 2,860 ms.

Queries that failed after the retry: 0; questions that needed the retry: 0.
