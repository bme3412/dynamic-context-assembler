# Text-to-SQL

One read-only SELECT over entities and edges, one retry on error, written by `gpt-4.1-mini`. 71 questions; mean over questions.

**In rows** is the share of gold answers named somewhere in the query's result rows.

| Hops | Type | n | F1 | Precision | Recall | In rows |
|---:|---|---:|---:|---:|---:|---:|
| 1 | board | 10 | 0.97 | 0.96 | 0.98 | 0.98 |
| 1 | officer | 5 | 0.45 | 0.43 | 1.00 | 1.00 |
| 1 | lookup_consultant | 6 | 0.00 | 0.00 | 0.00 | 0.00 |
| 1 | lookup_solicitor | 4 | 0.00 | 0.00 | 0.00 | 0.00 |
| 2 | shared_director | 10 | 0.91 | 0.87 | 1.00 | 1.00 |
| 2 | officer_on_board | 6 | 1.00 | 1.00 | 1.00 | 1.00 |
| 2 | subsidiary | 10 | 1.00 | 1.00 | 1.00 | 1.00 |
| 3 | director_elsewhere_subsidiary | 10 | 0.90 | 0.85 | 1.00 | 1.00 |
| 3 | competitor_director_elsewhere | 6 | 0.91 | 0.87 | 0.96 | 0.96 |
| 3 | competitor_shared_director | 4 | 0.69 | 0.57 | 0.92 | 0.92 |

| Hops | n | F1 | Precision | Recall | In rows |
|---:|---:|---:|---:|---:|---:|
| 1 | 25 | 0.48 | 0.47 | 0.59 | 0.59 |
| 2 | 26 | 0.97 | 0.95 | 1.00 | 1.00 |
| 3 | 20 | 0.86 | 0.80 | 0.97 | 0.97 |
| **all** | 71 | **0.76** | 0.74 | 0.85 | 0.85 |

Tokens per question: 1,556 in, 159 out. Latency p50: retrieval 0 ms, LLM 2,884 ms.

Queries that failed after the retry: 0; questions that needed the retry: 1.
