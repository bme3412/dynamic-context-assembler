# Supply questions (heldout): graph ceiling

Exact traversal of the graph, no model. 22 questions; 59 supply links mapped to named companies, 5 unnamed ('Customer A') left out.

| Hops | Type | n | F1 |
|---:|---|---:|---:|
| 1 | customers_of_supplier | 3 | 1.00 |
| 1 | named_customers | 3 | 0.33 |
| 1 | sells_to | 3 | 0.22 |
| 1 | shared_supplier | 2 | 1.00 |
| 1 | subsidiary_both | 1 | 1.00 |
| 1 | suppliers_of | 2 | 0.50 |
| 2 | competitor_subsidiary | 3 | 0.89 |
| 2 | competitor_uses_supplier | 3 | 0.93 |
| 2 | sells_to_suppliers_foundry | 1 | 0.86 |
| 2 | supplier_customer_subsidiary | 1 | 1.00 |
| 1 | **all 1-hop** | 14 | **0.62** |
| 2 | **all 2-hop** | 8 | **0.92** |
| | **all** | 22 | **0.73** |

Errors:

- h002 suppliers_of: missed ['Semiconductor Manufacturing International Corporation'], extra []
- h006 named_customers: missed ['Arrow Electronics, Inc.'], extra []
- h008 named_customers: missed ['Apple Inc.'], extra []
- h009 sells_to: missed ['Microchip Technology Inc'], extra []
- h010 sells_to: missed ['Lam Research Corp'], extra []
- h011 sells_to: missed ['Lam Research Corp'], extra []
- h012 competitor_uses_supplier: missed [], extra ['Intel Corp']
- h017 sells_to_suppliers_foundry: missed ['Lam Research Corp'], extra []
- h019 competitor_subsidiary: missed ['Marvell Technology, Inc.'], extra []
