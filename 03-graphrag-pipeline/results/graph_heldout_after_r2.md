# Local graph search

Link the question to corpus companies, expand up to 3 hops, facts to `gpt-4.1-mini`. 22 questions; mean over questions.

**In facts** is the share of gold answers named somewhere in the facts given to the model.

| Hops | Type | n | F1 | Precision | Recall | In facts |
|---:|---|---:|---:|---:|---:|---:|
| 1 | suppliers_of | 2 | 0.50 | 0.50 | 0.50 | 0.50 |
| 1 | customers_of_supplier | 3 | 0.22 | 0.33 | 0.17 | 0.00 |
| 1 | named_customers | 3 | 1.00 | 1.00 | 1.00 | 1.00 |
| 1 | sells_to | 3 | 0.33 | 0.33 | 0.33 | 0.33 |
| 1 | shared_supplier | 2 | 0.36 | 0.29 | 0.50 | 1.00 |
| 1 | subsidiary_both | 1 | 0.20 | 1.00 | 0.11 | 0.00 |
| 2 | competitor_uses_supplier | 3 | 0.27 | 0.22 | 0.33 | 1.00 |
| 2 | sells_to_suppliers_foundry | 1 | 0.00 | 0.00 | 0.00 | 0.80 |
| 2 | competitor_subsidiary | 3 | 0.66 | 0.56 | 0.83 | 1.00 |
| 2 | supplier_customer_subsidiary | 1 | 0.40 | 0.25 | 1.00 | 1.00 |

| Hops | n | F1 | Precision | Recall | In facts |
|---:|---:|---:|---:|---:|---:|
| 1 | 14 | 0.47 | 0.54 | 0.47 | 0.50 |
| 2 | 8 | 0.40 | 0.32 | 0.56 | 0.97 |
| **all** | 22 | **0.44** | 0.46 | 0.51 | 0.67 |

Tokens per question: 4,622 in, 132 out. Latency p50: retrieval 2 ms, LLM 1,940 ms.

