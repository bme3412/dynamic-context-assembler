# Supply questions (dev): graph ceiling

Exact traversal of the graph, no model. 31 questions; 73 supply links mapped to named companies, 5 unnamed ('Customer A') left out.

| Hops | Type | n | F1 |
|---:|---|---:|---:|
| 1 | customers_of_supplier | 7 | 1.00 |
| 1 | named_customers | 3 | 1.00 |
| 1 | sells_to | 3 | 1.00 |
| 1 | shared_supplier | 1 | 1.00 |
| 1 | subsidiary_both | 1 | 0.96 |
| 1 | suppliers_of | 7 | 1.00 |
| 2 | competitor_subsidiary | 3 | 0.93 |
| 2 | competitor_uses_supplier | 3 | 1.00 |
| 2 | sells_to_suppliers_foundry | 1 | 1.00 |
| 2 | shared_supplier_competitors | 1 | 1.00 |
| 2 | supplier_customer_subsidiary | 1 | 1.00 |
| 1 | **all 1-hop** | 22 | **1.00** |
| 2 | **all 2-hop** | 9 | **0.98** |
| | **all** | 31 | **0.99** |

Errors:

- s027 competitor_subsidiary: missed ['Marvell Technology, Inc.'], extra []
- s031 subsidiary_both: missed ['SYNOPSYS INC'], extra []
