# Local graph search

Link the question to corpus companies, expand up to 3 hops, facts to `claude-opus-5-5`. 31 questions; mean over questions.

**In facts** is the share of gold answers named somewhere in the facts given to the model.

| Hops | Type | n | F1 | Precision | Recall | In facts |
|---:|---|---:|---:|---:|---:|---:|
| 1 | suppliers_of | 7 | 0.99 | 0.98 | 1.00 | 1.00 |
| 1 | customers_of_supplier | 7 | 0.29 | 0.29 | 0.29 | 0.29 |
| 1 | named_customers | 3 | 1.00 | 1.00 | 1.00 | 1.00 |
| 1 | sells_to | 3 | 0.00 | 0.00 | 0.00 | 0.00 |
| 1 | shared_supplier | 1 | 1.00 | 1.00 | 1.00 | 1.00 |
| 1 | subsidiary_both | 1 | 0.00 | 0.00 | 0.00 | 0.00 |
| 2 | competitor_uses_supplier | 3 | 0.00 | 0.00 | 0.00 | 1.00 |
| 2 | shared_supplier_competitors | 1 | 0.00 | 0.00 | 0.00 | 1.00 |
| 2 | sells_to_suppliers_foundry | 1 | 0.00 | 0.00 | 0.00 | 0.40 |
| 2 | competitor_subsidiary | 3 | 0.93 | 1.00 | 0.89 | 1.00 |
| 2 | supplier_customer_subsidiary | 1 | 0.00 | 0.00 | 0.00 | 0.00 |

| Hops | n | F1 | Precision | Recall | In facts |
|---:|---:|---:|---:|---:|---:|
| 1 | 22 | 0.59 | 0.59 | 0.59 | 0.59 |
| 2 | 9 | 0.31 | 0.33 | 0.30 | 0.82 |
| **all** | 31 | **0.51** | 0.51 | 0.51 | 0.66 |

Tokens per question: 8,172 in, 189 out. Latency p50: retrieval 2 ms, LLM 2,284 ms.
