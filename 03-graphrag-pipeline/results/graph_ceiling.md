# The graph's ceiling

F1 of a hand-written exact traversal per question type, run on the extracted graph with no model: what a perfect query would get. *Exact strings* keys people by the name as extracted (no entity resolution).

| Hops | Type | n | Resolved | Exact strings |
|---:|---|---:|---:|---:|
| 1 | board | 10 | 0.97 | 0.81 |
| 1 | officer | 5 | 0.93 | 0.80 |
| 1 | lookup_consultant | 6 | 0.00 | 0.00 |
| 1 | lookup_solicitor | 4 | 0.00 | 0.00 |
| 2 | shared_director | 10 | 0.91 | 0.93 |
| 2 | officer_on_board | 6 | 1.00 | 1.00 |
| 2 | subsidiary | 10 | 0.97 | 0.97 |
| 3 | director_elsewhere_subsidiary | 10 | 0.90 | 0.80 |
| 3 | competitor_director_elsewhere | 6 | 0.91 | 0.85 |
| 3 | competitor_shared_director | 4 | 0.89 | 0.92 |

| Hops | n | Resolved | Exact strings |
|---:|---:|---:|---:|
| 1 | 25 | 0.57 | 0.48 |
| 2 | 26 | 0.95 | 0.96 |
| 3 | 20 | 0.90 | 0.84 |
| **all** | 71 | **0.80** | **0.76** |
