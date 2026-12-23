# Enforcement ladder: dev

Same prompt, same model (`gpt-4.1-mini`, temperature 0), same questions; only the enforcement changes. Values are means over runs; n = questions per run.

| Level | Enforcement | Runs | n | Parsed | Schema-valid | Call correct | Call exact | Answer F1 | Input tok / q | Output tok / q | Cost / 100 q | Latency (s) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | prompt | 1 | 31 | 100% | 97% | 61% | 61% | 0.62 | 1,859 | 38 | $0.037 | 1.5 |
| 2 | json_mode | 1 | 31 | 100% | 97% | 55% | 55% | 0.54 | 1,859 | 42 | $0.033 | 1.4 |
| 3 | strict | 1 | 31 | 100% | 100% | 84% | 81% | 0.85 | 3,090 | 34 | $0.050 | 1.4 |

Wrong calls (first run):

- L1: s001 (suppliers_of), s003 (suppliers_of), s004 (suppliers_of), s007 (suppliers_of), s012 (customers_of_supplier, invalid), s015 (named_customers), s016 (named_customers), s017 (named_customers), s018 (sells_to), s020 (sells_to), s024 (shared_supplier_competitors), s026 (sells_to_suppliers_foundry)
- L2: s001 (suppliers_of), s003 (suppliers_of), s004 (suppliers_of), s005 (suppliers_of), s006 (suppliers_of), s007 (suppliers_of), s012 (customers_of_supplier, invalid), s015 (named_customers), s016 (named_customers), s017 (named_customers), s018 (sells_to), s020 (sells_to), s024 (shared_supplier_competitors), s026 (sells_to_suppliers_foundry)
- L3: s001 (suppliers_of), s003 (suppliers_of), s007 (suppliers_of), s016 (named_customers), s026 (sells_to_suppliers_foundry)
