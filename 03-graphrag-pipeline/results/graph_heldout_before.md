# Local graph search

Link the question to corpus companies, expand up to 3 hops, facts to `gpt-4.1-mini`. 22 questions; mean over questions.

**In facts** is the share of gold answers named somewhere in the facts given to the model.

| Hops | Type | n | F1 | Precision | Recall | In facts |
|---:|---|---:|---:|---:|---:|---:|
| 1 | suppliers_of | 2 | 0.50 | 0.50 | 0.50 | 0.50 |
| 1 | customers_of_supplier | 3 | 0.22 | 0.33 | 0.17 | 0.00 |
| 1 | named_customers | 3 | 0.33 | 0.33 | 0.33 | 0.33 |
| 1 | sells_to | 3 | 0.00 | 0.00 | 0.00 | 0.00 |
| 1 | shared_supplier | 2 | 0.40 | 0.33 | 0.50 | 1.00 |
| 1 | subsidiary_both | 1 | 0.20 | 1.00 | 0.11 | 0.00 |
| 2 | competitor_uses_supplier | 3 | 0.33 | 0.33 | 0.33 | 1.00 |
| 2 | sells_to_suppliers_foundry | 1 | 0.00 | 0.00 | 0.00 | 0.75 |
| 2 | competitor_subsidiary | 3 | 0.68 | 0.64 | 0.75 | 1.00 |
| 2 | supplier_customer_subsidiary | 1 | 0.50 | 0.33 | 1.00 | 1.00 |

| Hops | n | F1 | Precision | Recall | In facts |
|---:|---:|---:|---:|---:|---:|
| 1 | 14 | 0.26 | 0.33 | 0.26 | 0.29 |
| 2 | 8 | 0.44 | 0.41 | 0.53 | 0.97 |
| **all** | 22 | **0.33** | 0.36 | 0.36 | 0.53 |

Tokens per question: 4,610 in, 127 out. Latency p50: retrieval 1 ms, LLM 2,258 ms.

