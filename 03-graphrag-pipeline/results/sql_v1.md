# Text-to-SQL

One read-only SELECT over entities and edges, one retry on error, written by `gpt-4.1-mini`. 71 questions; mean over questions.

**In rows** is the share of gold answers named somewhere in the query's result rows.

| Hops | Type | n | F1 | Precision | Recall | In rows |
|---:|---|---:|---:|---:|---:|---:|
| 1 | board | 10 | 0.97 | 0.96 | 0.98 | 0.98 |
| 1 | officer | 5 | 0.75 | 0.71 | 1.00 | 1.00 |
| 1 | lookup_consultant | 6 | 0.00 | 0.00 | 0.00 | 0.00 |
| 1 | lookup_solicitor | 4 | 0.00 | 0.00 | 0.00 | 0.00 |
| 2 | shared_director | 10 | 0.91 | 0.87 | 1.00 | 1.00 |
| 2 | officer_on_board | 6 | 1.00 | 1.00 | 1.00 | 1.00 |
| 2 | subsidiary | 10 | 0.00 | 0.00 | 0.00 | 0.00 |
| 3 | director_elsewhere_subsidiary | 10 | 0.60 | 0.55 | 0.70 | 0.70 |
| 3 | competitor_director_elsewhere | 6 | 0.91 | 0.87 | 0.96 | 0.96 |
| 3 | competitor_shared_director | 4 | 0.45 | 0.30 | 0.92 | 0.92 |

| Hops | n | F1 | Precision | Recall | In rows |
|---:|---:|---:|---:|---:|---:|
| 1 | 25 | 0.54 | 0.53 | 0.59 | 0.59 |
| 2 | 26 | 0.58 | 0.56 | 0.62 | 0.62 |
| 3 | 20 | 0.66 | 0.60 | 0.82 | 0.82 |
| **all** | 71 | **0.59** | 0.56 | 0.66 | 0.66 |

Tokens per question: 1,185 in, 258 out. Latency p50: retrieval 0 ms, LLM 3,479 ms.

Queries that failed after the retry: 0; questions that needed the retry: 7.
