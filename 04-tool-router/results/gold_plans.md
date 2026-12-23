# Gold plans vs 03's perfect query

Each question's gold plan, run on the graph, against 03's exact-traversal answers.

| Set | Id | Type | Plan answers | 03 answers | Same |
|---|---|---|---:|---:|---|
| dev | s001 | suppliers_of | 8 | 8 | yes |
| dev | s002 | suppliers_of | 7 | 7 | yes |
| dev | s003 | suppliers_of | 8 | 8 | yes |
| dev | s004 | suppliers_of | 5 | 5 | yes |
| dev | s005 | suppliers_of | 8 | 8 | yes |
| dev | s006 | suppliers_of | 3 | 3 | yes |
| dev | s007 | suppliers_of | 2 | 2 | yes |
| dev | s008 | customers_of_supplier | 7 | 7 | yes |
| dev | s009 | customers_of_supplier | 4 | 4 | yes |
| dev | s010 | customers_of_supplier | 3 | 3 | yes |
| dev | s011 | customers_of_supplier | 3 | 3 | yes |
| dev | s012 | customers_of_supplier | 2 | 2 | yes |
| dev | s013 | customers_of_supplier | 3 | 3 | yes |
| dev | s014 | customers_of_supplier | 2 | 2 | yes |
| dev | s015 | named_customers | 4 | 4 | yes |
| dev | s016 | named_customers | 15 | 15 | yes |
| dev | s017 | named_customers | 4 | 4 | yes |
| dev | s018 | sells_to | 3 | 3 | yes |
| dev | s019 | sells_to | 3 | 3 | yes |
| dev | s020 | sells_to | 4 | 4 | yes |
| dev | s021 | competitor_uses_supplier | 4 | 4 | yes |
| dev | s022 | competitor_uses_supplier | 5 | 5 | yes |
| dev | s023 | competitor_uses_supplier | 3 | 3 | yes |
| dev | s024 | shared_supplier_competitors | 4 | 4 | yes |
| dev | s025 | shared_supplier | 3 | 3 | yes |
| dev | s026 | sells_to_suppliers_foundry | 5 | 5 | yes |
| dev | s027 | competitor_subsidiary | 2 | 2 | yes |
| dev | s028 | competitor_subsidiary | 4 | 4 | yes |
| dev | s029 | competitor_subsidiary | 3 | 3 | yes |
| dev | s030 | supplier_customer_subsidiary | 2 | 2 | yes |
| dev | s031 | subsidiary_both | 13 | 13 | yes |
| heldout | h001 | suppliers_of | 1 | 1 | yes |
| heldout | h002 | suppliers_of | 0 | 0 | yes |
| heldout | h003 | customers_of_supplier | 2 | 2 | yes |
| heldout | h004 | customers_of_supplier | 2 | 2 | yes |
| heldout | h005 | customers_of_supplier | 1 | 1 | yes |
| heldout | h006 | named_customers | 1 | 1 | yes |
| heldout | h007 | named_customers | 1 | 1 | yes |
| heldout | h008 | named_customers | 1 | 1 | yes |
| heldout | h009 | sells_to | 2 | 2 | yes |
| heldout | h010 | sells_to | 1 | 1 | yes |
| heldout | h011 | sells_to | 1 | 1 | yes |
| heldout | h012 | competitor_uses_supplier | 2 | 2 | yes |
| heldout | h013 | competitor_uses_supplier | 2 | 2 | yes |
| heldout | h014 | competitor_uses_supplier | 2 | 2 | yes |
| heldout | h015 | shared_supplier | 4 | 4 | yes |
| heldout | h016 | shared_supplier | 3 | 3 | yes |
| heldout | h017 | sells_to_suppliers_foundry | 5 | 5 | yes |
| heldout | h018 | competitor_subsidiary | 4 | 4 | yes |
| heldout | h019 | competitor_subsidiary | 1 | 1 | yes |
| heldout | h020 | competitor_subsidiary | 4 | 4 | yes |
| heldout | h021 | supplier_customer_subsidiary | 1 | 1 | yes |
| heldout | h022 | subsidiary_both | 18 | 18 | yes |

53 of 53 identical.
