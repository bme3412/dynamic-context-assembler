# Text-to-SQL

One read-only SELECT over entities and edges, one retry on error, written by `gpt-4.1-mini`. 22 questions; mean over questions.

**In rows** is the share of gold answers named somewhere in the query's result rows.

| Hops | Type | n | F1 | Precision | Recall | In rows |
|---:|---|---:|---:|---:|---:|---:|
| 1 | suppliers_of | 2 | 0.50 | 0.50 | 0.50 | 0.50 |
| 1 | customers_of_supplier | 3 | 0.56 | 0.67 | 0.50 | 0.50 |
| 1 | named_customers | 3 | 1.00 | 1.00 | 1.00 | 1.00 |
| 1 | sells_to | 3 | 0.67 | 0.67 | 0.67 | 0.67 |
| 1 | shared_supplier | 2 | 0.50 | 0.50 | 0.50 | 0.50 |
| 1 | subsidiary_both | 1 | 1.00 | 1.00 | 1.00 | 1.00 |
| 2 | competitor_uses_supplier | 3 | 1.00 | 1.00 | 1.00 | 1.00 |
| 2 | sells_to_suppliers_foundry | 1 | 0.00 | 0.00 | 0.00 | 0.00 |
| 2 | competitor_subsidiary | 3 | 0.89 | 1.00 | 0.83 | 0.83 |
| 2 | supplier_customer_subsidiary | 1 | 1.00 | 1.00 | 1.00 | 1.00 |

| Hops | n | F1 | Precision | Recall | In rows |
|---:|---:|---:|---:|---:|---:|
| 1 | 14 | 0.69 | 0.71 | 0.68 | 0.68 |
| 2 | 8 | 0.83 | 0.88 | 0.81 | 0.81 |
| **all** | 22 | **0.74** | 0.77 | 0.73 | 0.73 |

Tokens per question: 1,528 in, 110 out. Latency p50: retrieval 0 ms, LLM 2,244 ms.

