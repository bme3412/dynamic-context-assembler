# Enforcement ladder: heldout

Same prompt, same model (`gpt-4.1-mini`, temperature 0), same questions; only the enforcement changes. Level 0 is project 03's free text-to-SQL (its own prompt, one retry on a failed query), regraded here by id. Values are means over runs, with the range across runs in brackets; n = questions per run. For level 0, 'parsed' and 'schema-valid' mean the query ran.

| Level | Enforcement | Runs | n | Parsed | Schema-valid | Call correct | Answer F1 | 1-hop F1 | 2-hop F1 | Input tok / q | Output tok / q | Cost / 100 q | Latency (s) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | free SQL (03) | 3 | 22 | 100% | 100% | 71% (68%–77%) | 0.68 (0.65–0.74) | 0.64 | 0.75 | 1,528 | 111 | $0.079 | 2.3 |
| 1 | prompt | 3 | 22 | 100% | 100% | 73% | 0.67 | 0.57 | 0.83 | 1,857 | 36 | $0.031 | 1.4 |
| 2 | json_mode | 3 | 22 | 100% | 98% | 70% (68%–73%) | 0.64 (0.62–0.67) | 0.52 | 0.83 | 1,857 | 37 | $0.034 | 1.4 |
| 3 | strict | 3 | 22 | 100% | 100% | 83% (82%–86%) | 0.77 (0.76–0.80) | 0.74 | 0.83 | 3,088 | 33 | $0.044 | 1.4 |
| 4 | strict + checks + retry | 3 | 22 | 100% | 100% | 95% | 0.89 | 0.93 | 0.83 | 4,097 | 43 | $0.057 | 1.8 |

Why calls went wrong, summed over all runs (`src/router/taxonomy.py`). graph_gap is a right call whose answer is still wrong, because of the graph.

| Label | L1 | L2 | L3 | L4 |
|---|---:|---:|---:|---:|
| invalid | 0 | 1 | 0 | 0 |
| list_as_chain | 11 | 12 | 8 | 0 |
| wrong_direction | 1 | 0 | 1 | 0 |
| wrong_entity | 0 | 0 | 0 | 0 |
| wrong_argument | 0 | 0 | 0 | 0 |
| extra_step | 0 | 0 | 0 | 0 |
| missing_step | 0 | 0 | 0 | 0 |
| wrong_shape | 6 | 7 | 2 | 3 |
| graph_gap | 6 | 6 | 6 | 6 |
| *right* | 42 | 40 | 49 | 57 |

Wrong calls in every run:

- L0: h003, h005, h009, h016, h017
- L1: h006, h007, h008, h009, h017
- L2: h001, h006, h007, h008, h009, h017
- L3: h007, h008, h017
- L4: h017
