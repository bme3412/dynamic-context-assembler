# Text-to-SQL

One read-only SELECT over entities and edges, one retry on error, written by `gpt-4.1-mini`. 31 questions; mean over questions.

**In rows** is the share of gold answers named somewhere in the query's result rows.

| Hops | Type | n | F1 | Precision | Recall | In rows |
|---:|---|---:|---:|---:|---:|---:|
| 1 | suppliers_of | 7 | 0.00 | 0.00 | 0.00 | 0.00 |
| 1 | customers_of_supplier | 7 | 0.84 | 0.83 | 0.86 | 0.86 |
| 1 | named_customers | 3 | 0.33 | 0.33 | 0.33 | 0.33 |
| 1 | sells_to | 3 | 0.30 | 0.67 | 0.19 | 0.25 |
| 1 | shared_supplier | 1 | 1.00 | 1.00 | 1.00 | 1.00 |
| 1 | subsidiary_both | 1 | 0.96 | 1.00 | 0.93 | 0.93 |
| 2 | competitor_uses_supplier | 3 | 0.33 | 0.33 | 0.33 | 0.33 |
| 2 | shared_supplier_competitors | 1 | 1.00 | 1.00 | 1.00 | 1.00 |
| 2 | sells_to_suppliers_foundry | 1 | 0.00 | 0.00 | 0.00 | 0.00 |
| 2 | competitor_subsidiary | 3 | 0.33 | 0.33 | 0.33 | 0.33 |
| 2 | supplier_customer_subsidiary | 1 | 0.00 | 0.00 | 0.00 | 0.00 |

| Hops | n | F1 | Precision | Recall | In rows |
|---:|---:|---:|---:|---:|---:|
| 1 | 22 | 0.44 | 0.49 | 0.43 | 0.44 |
| 2 | 9 | 0.33 | 0.33 | 0.33 | 0.33 |
| **all** | 31 | **0.41** | 0.45 | 0.40 | 0.41 |

Tokens per question: 1,595 in, 205 out. Latency p50: retrieval 0 ms, LLM 3,715 ms.

