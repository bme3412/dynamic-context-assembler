# Local graph search

Link the question to corpus companies, expand up to 3 hops, facts to `gpt-4.1-mini`. 31 questions; mean over questions.

**In facts** is the share of gold answers named somewhere in the facts given to the model.

| Hops | Type | n | F1 | Precision | Recall | In facts |
|---:|---|---:|---:|---:|---:|---:|
| 1 | suppliers_of | 7 | 0.99 | 0.98 | 1.00 | 1.00 |
| 1 | customers_of_supplier | 7 | 0.52 | 0.68 | 0.47 | 0.29 |
| 1 | named_customers | 3 | 1.00 | 1.00 | 1.00 | 1.00 |
| 1 | sells_to | 3 | 0.00 | 0.00 | 0.00 | 0.00 |
| 1 | shared_supplier | 1 | 1.00 | 1.00 | 1.00 | 1.00 |
| 1 | subsidiary_both | 1 | 0.12 | 0.50 | 0.07 | 0.00 |
| 2 | competitor_uses_supplier | 3 | 0.00 | 0.00 | 0.00 | 1.00 |
| 2 | shared_supplier_competitors | 1 | 0.67 | 1.00 | 0.50 | 1.00 |
| 2 | sells_to_suppliers_foundry | 1 | 0.00 | 0.00 | 0.00 | 0.40 |
| 2 | competitor_subsidiary | 3 | 0.83 | 0.93 | 0.78 | 1.00 |
| 2 | supplier_customer_subsidiary | 1 | 0.00 | 0.00 | 0.00 | 0.00 |

| Hops | n | F1 | Precision | Recall | In facts |
|---:|---:|---:|---:|---:|---:|
| 1 | 22 | 0.67 | 0.73 | 0.65 | 0.59 |
| 2 | 9 | 0.35 | 0.42 | 0.31 | 0.82 |
| **all** | 31 | **0.58** | 0.64 | 0.55 | 0.66 |

Tokens per question: 4,009 in, 134 out. Latency p50: retrieval 2 ms, LLM 2,262 ms.

