# Enforcement ladder: dev

Same prompt, same model (`gpt-4.1-mini`, temperature 0), same questions; only the enforcement changes. Level 0 is project 03's free text-to-SQL (its own prompt, one retry on a failed query), regraded here by id. Values are means over runs, with the range across runs in brackets; n = questions per run. For level 0, 'parsed' and 'schema-valid' mean the query ran.

| Level | Enforcement | Runs | n | Parsed | Schema-valid | Call correct | Answer F1 | 1-hop F1 | 2-hop F1 | Input tok / q | Output tok / q | Cost / 100 q | Latency (s) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | free SQL (03) | 3 | 31 | 100% | 100% | 71% (68%–77%) | 0.82 (0.79–0.87) | 0.82 | 0.82 | 1,530 | 112 | $0.079 | 2.4 |
| 1 | prompt | 3 | 31 | 100% | 97% | 58% (55%–61%) | 0.58 (0.54–0.62) | 0.47 | 0.84 | 1,859 | 42 | $0.035 | 1.7 |
| 2 | json_mode | 3 | 31 | 100% | 97% | 56% (55%–58%) | 0.55 (0.54–0.57) | 0.44 | 0.83 | 1,859 | 43 | $0.033 | 1.6 |
| 3 | strict | 3 | 31 | 100% | 100% | 80% (74%–84%) | 0.80 (0.73–0.85) | 0.77 | 0.87 | 3,090 | 37 | $0.046 | 1.5 |
| 4 | strict + checks + retry | 3 | 31 | 100% | 100% | 95% (94%–97%) | 0.95 (0.94–0.96) | 1.00 | 0.82 | 3,890 | 44 | $0.053 | 1.8 |

Why calls went wrong, summed over all runs (`src/router/taxonomy.py`). graph_gap is a right call whose answer is still wrong, because of the graph.

| Label | L1 | L2 | L3 | L4 |
|---|---:|---:|---:|---:|
| invalid | 3 | 3 | 0 | 0 |
| list_as_chain | 26 | 28 | 16 | 0 |
| wrong_direction | 0 | 1 | 0 | 1 |
| wrong_entity | 0 | 0 | 0 | 0 |
| wrong_argument | 1 | 0 | 0 | 2 |
| extra_step | 0 | 1 | 0 | 0 |
| missing_step | 0 | 0 | 0 | 0 |
| wrong_shape | 9 | 8 | 3 | 2 |
| graph_gap | 6 | 6 | 6 | 6 |
| *right* | 48 | 46 | 68 | 82 |

Wrong calls in every run:

- L0: s001, s002, s007, s013, s014, s017, s026
- L1: s001, s003, s004, s007, s012, s015, s016, s017, s018, s020, s026
- L2: s001, s003, s004, s006, s007, s012, s015, s016, s017, s018, s020, s026
- L3: s001, s003, s007, s016, s026
- L4: s026
