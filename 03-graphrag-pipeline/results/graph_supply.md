# Local graph search

Link the question to corpus companies, expand up to 3 hops, facts to `gpt-4.1-mini`. 31 questions; mean over questions.

**In facts** is the share of gold answers named somewhere in the facts given to the model.

| Hops | Type | n | F1 | Precision | Recall | In facts |
|---:|---|---:|---:|---:|---:|---:|
| 1 | suppliers_of | 7 | 0.96 | 0.95 | 0.98 | 1.00 |
| 1 | customers_of_supplier | 7 | 0.51 | 0.64 | 0.47 | 0.29 |
| 1 | named_customers | 3 | 0.62 | 0.67 | 0.58 | 0.58 |
| 1 | sells_to | 3 | 0.00 | 0.00 | 0.00 | 0.00 |
| 1 | shared_supplier | 1 | 1.00 | 1.00 | 1.00 | 1.00 |
| 1 | subsidiary_both | 1 | 0.25 | 1.00 | 0.14 | 0.00 |
| 2 | competitor_uses_supplier | 3 | 0.00 | 0.00 | 0.00 | 1.00 |
| 2 | shared_supplier_competitors | 1 | 0.40 | 1.00 | 0.25 | 1.00 |
| 2 | sells_to_suppliers_foundry | 1 | 0.00 | 0.00 | 0.00 | 0.25 |
| 2 | competitor_subsidiary | 3 | 0.80 | 0.89 | 0.78 | 1.00 |
| 2 | supplier_customer_subsidiary | 1 | 0.00 | 0.00 | 0.00 | 0.00 |

| Hops | n | F1 | Precision | Recall | In facts |
|---:|---:|---:|---:|---:|---:|
| 1 | 22 | 0.61 | 0.69 | 0.59 | 0.53 |
| 2 | 9 | 0.31 | 0.41 | 0.29 | 0.81 |
| **all** | 31 | **0.52** | 0.61 | 0.50 | 0.61 |

Tokens per question: 3,998 in, 123 out. Latency p50: retrieval 2 ms, LLM 2,414 ms.

