# Comparison

Mean F1 over questions, averaged over runs. *1-hop graph* leaves out the lookups (compensation consultant, proxy solicitor), which are shown separately: the schema has no relation for them.

| Mode | Runs | 1-hop graph | Lookups | 2-hop | 3-hop | All | Range (All) | Tokens / q | p50 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Hybrid RAG (baseline) | 3 | 0.93 | 1.00 | 0.79 | 0.15 | **0.67** | 0.66–0.68 | 4,688 | 3,658 |
| Local graph search | 3 | 0.88 | 0.00 | 0.66 | 0.43 | **0.55** | 0.53–0.57 | 5,496 | 3,372 |
| Text-to-SQL | 3 | 0.77 | 0.00 | 0.94 | 0.76 | **0.72** | 0.70–0.74 | 1,640 | 3,464 |
| Graph search, no resolution | 1 | 0.80 | 0.00 | 0.69 | 0.39 | **0.53** | 0.53–0.53 | 6,025 | 3,586 |

Ceiling (exact traversal of the extracted graph, no model): see [graph_ceiling.md](graph_ceiling.md).

## By question type (F1, mean over runs)

| Hops | Type | n | Hybrid RAG (baseline) | Local graph search | Text-to-SQL | Graph search, no resolution |
|---:|---|---:|---:|---:|---:|---:|
| 1 | board | 10 | 0.89 | 0.92 | 0.97 | 0.84 |
| 1 | officer | 5 | 1.00 | 0.80 | 0.37 | 0.73 |
| 1 | lookup_consultant | 6 | 1.00 | 0.00 | 0.00 | 0.00 |
| 1 | lookup_solicitor | 4 | 1.00 | 0.00 | 0.00 | 0.00 |
| 2 | shared_director | 10 | 0.57 | 0.54 | 0.91 | 0.60 |
| 2 | officer_on_board | 6 | 0.86 | 0.50 | 0.89 | 0.51 |
| 2 | subsidiary | 10 | 0.96 | 0.87 | 1.00 | 0.89 |
| 3 | director_elsewhere_subsidiary | 10 | 0.26 | 0.58 | 0.77 | 0.62 |
| 3 | competitor_director_elsewhere | 6 | 0.00 | 0.38 | 0.91 | 0.18 |
| 3 | competitor_shared_director | 4 | 0.12 | 0.14 | 0.50 | 0.14 |
