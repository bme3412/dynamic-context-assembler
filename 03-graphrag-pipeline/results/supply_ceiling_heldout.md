# Supply questions (heldout): graph ceiling

Exact traversal of the graph, no model. 22 questions; 73 supply links mapped to named companies, 5 unnamed ('Customer A') left out.

| Hops | Type | n | F1 |
|---:|---|---:|---:|
| 1 | customers_of_supplier | 3 | 1.00 |
| 1 | named_customers | 3 | 1.00 |
| 1 | sells_to | 3 | 1.00 |
| 1 | shared_supplier | 2 | 1.00 |
| 1 | subsidiary_both | 1 | 1.00 |
| 1 | suppliers_of | 2 | 0.50 |
| 2 | competitor_subsidiary | 3 | 0.89 |
| 2 | competitor_uses_supplier | 3 | 1.00 |
| 2 | sells_to_suppliers_foundry | 1 | 1.00 |
| 2 | supplier_customer_subsidiary | 1 | 1.00 |
| 1 | **all 1-hop** | 14 | **0.93** |
| 2 | **all 2-hop** | 8 | **0.96** |
| | **all** | 22 | **0.94** |

Errors:

- h002 suppliers_of: missed ['Semiconductor Manufacturing International Corporation'], extra []
- h019 competitor_subsidiary: missed ['Marvell Technology, Inc.'], extra []
