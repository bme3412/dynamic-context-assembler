# Text-to-SQL

One read-only SELECT over entities and edges, one retry on error, written by `gpt-4.1-mini`. 31 questions; mean over questions.

**In rows** is the share of gold answers named somewhere in the query's result rows.

| Hops | Type | n | F1 | Precision | Recall | In rows |
|---:|---|---:|---:|---:|---:|---:|
| 1 | suppliers_of | 7 | 0.92 | 0.98 | 0.89 | 0.89 |
| 1 | customers_of_supplier | 7 | 0.71 | 0.71 | 0.71 | 0.71 |
| 1 | named_customers | 3 | 0.89 | 1.00 | 0.83 | 0.83 |
| 1 | sells_to | 3 | 0.33 | 0.33 | 0.33 | 0.33 |
| 1 | shared_supplier | 1 | 1.00 | 1.00 | 1.00 | 1.00 |
| 1 | subsidiary_both | 1 | 0.96 | 1.00 | 0.93 | 0.93 |
| 2 | competitor_uses_supplier | 3 | 0.67 | 0.67 | 0.67 | 0.67 |
| 2 | shared_supplier_competitors | 1 | 1.00 | 1.00 | 1.00 | 1.00 |
| 2 | sells_to_suppliers_foundry | 1 | 0.00 | 0.00 | 0.00 | 0.00 |
| 2 | competitor_subsidiary | 3 | 0.27 | 0.33 | 0.22 | 0.22 |
| 2 | supplier_customer_subsidiary | 1 | 1.00 | 1.00 | 1.00 | 1.00 |

| Hops | n | F1 | Precision | Recall | In rows |
|---:|---:|---:|---:|---:|---:|
| 1 | 22 | 0.78 | 0.81 | 0.76 | 0.76 |
| 2 | 9 | 0.53 | 0.56 | 0.52 | 0.52 |
| **all** | 31 | **0.71** | 0.74 | 0.69 | 0.69 |

Tokens per question: 1,697 in, 181 out. Latency p50: retrieval 0 ms, LLM 3,103 ms.

