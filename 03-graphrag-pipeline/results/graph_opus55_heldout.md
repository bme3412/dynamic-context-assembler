# Local graph search

Link the question to corpus companies, expand up to 3 hops, facts to `claude-opus-5-5`. 22 questions; mean over questions.

**In facts** is the share of gold answers named somewhere in the facts given to the model.

| Hops | Type | n | F1 | Precision | Recall | In facts |
|---:|---|---:|---:|---:|---:|---:|
| 1 | suppliers_of | 2 | 0.50 | 0.50 | 0.50 | 0.50 |
| 1 | customers_of_supplier | 3 | 0.00 | 0.00 | 0.00 | 0.00 |
| 1 | named_customers | 3 | 1.00 | 1.00 | 1.00 | 1.00 |
| 1 | sells_to | 3 | 0.33 | 0.33 | 0.33 | 0.33 |
| 1 | shared_supplier | 2 | 0.50 | 0.50 | 0.50 | 1.00 |
| 1 | subsidiary_both | 1 | 0.00 | 0.00 | 0.00 | 0.00 |
| 2 | competitor_uses_supplier | 3 | 0.33 | 0.33 | 0.33 | 1.00 |
| 2 | sells_to_suppliers_foundry | 1 | 0.00 | 0.00 | 0.00 | 0.80 |
| 2 | competitor_subsidiary | 3 | 0.89 | 1.00 | 0.83 | 1.00 |
| 2 | supplier_customer_subsidiary | 1 | 0.00 | 0.00 | 0.00 | 1.00 |

| Hops | n | F1 | Precision | Recall | In facts |
|---:|---:|---:|---:|---:|---:|
| 1 | 14 | 0.43 | 0.43 | 0.43 | 0.50 |
| 2 | 8 | 0.46 | 0.50 | 0.44 | 0.97 |
| **all** | 22 | **0.44** | 0.45 | 0.43 | 0.67 |

Tokens per question: 9,467 in, 167 out. Latency p50: retrieval 2 ms, LLM 2,000 ms.
