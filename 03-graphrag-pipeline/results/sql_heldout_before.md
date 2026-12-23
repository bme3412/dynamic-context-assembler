# Text-to-SQL

One read-only SELECT over entities and edges, one retry on error, written by `gpt-4.1-mini`. 22 questions; mean over questions.

**In rows** is the share of gold answers named somewhere in the query's result rows.

| Hops | Type | n | F1 | Precision | Recall | In rows |
|---:|---|---:|---:|---:|---:|---:|
| 1 | suppliers_of | 2 | 0.00 | 0.00 | 0.00 | 0.00 |
| 1 | customers_of_supplier | 3 | 0.67 | 0.67 | 0.67 | 0.67 |
| 1 | named_customers | 3 | 0.33 | 0.33 | 0.33 | 0.33 |
| 1 | sells_to | 3 | 0.00 | 0.00 | 0.00 | 0.00 |
| 1 | shared_supplier | 2 | 0.50 | 0.50 | 0.50 | 0.50 |
| 1 | subsidiary_both | 1 | 1.00 | 1.00 | 1.00 | 1.00 |
| 2 | competitor_uses_supplier | 3 | 0.67 | 0.67 | 0.67 | 0.67 |
| 2 | sells_to_suppliers_foundry | 1 | 0.00 | 0.00 | 0.00 | 0.00 |
| 2 | competitor_subsidiary | 3 | 0.33 | 0.33 | 0.33 | 0.33 |
| 2 | supplier_customer_subsidiary | 1 | 1.00 | 1.00 | 1.00 | 1.00 |

| Hops | n | F1 | Precision | Recall | In rows |
|---:|---:|---:|---:|---:|---:|
| 1 | 14 | 0.36 | 0.36 | 0.36 | 0.36 |
| 2 | 8 | 0.50 | 0.50 | 0.50 | 0.50 |
| **all** | 22 | **0.41** | 0.41 | 0.41 | 0.41 |

Tokens per question: 1,638 in, 201 out. Latency p50: retrieval 0 ms, LLM 3,288 ms.

