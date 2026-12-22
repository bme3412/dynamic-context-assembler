# Local graph search

Link the question to corpus companies, expand up to 3 hops, facts to `gpt-4.1-mini`. 71 questions; mean over questions.

**In facts** is the share of gold answers named somewhere in the facts given to the model.

| Hops | Type | n | F1 | Precision | Recall | In facts |
|---:|---|---:|---:|---:|---:|---:|
| 1 | board | 10 | 0.91 | 0.89 | 0.95 | 0.98 |
| 1 | officer | 5 | 0.80 | 0.80 | 0.80 | 1.00 |
| 1 | lookup_consultant | 6 | 0.00 | 0.00 | 0.00 | 0.00 |
| 1 | lookup_solicitor | 4 | 0.00 | 0.00 | 0.00 | 0.00 |
| 2 | shared_director | 10 | 0.53 | 0.44 | 0.90 | 1.00 |
| 2 | officer_on_board | 6 | 0.50 | 0.39 | 0.83 | 1.00 |
| 2 | subsidiary | 10 | 0.89 | 0.90 | 0.90 | 1.00 |
| 3 | director_elsewhere_subsidiary | 10 | 0.73 | 0.70 | 0.80 | 1.00 |
| 3 | competitor_director_elsewhere | 6 | 0.31 | 0.25 | 0.96 | 0.96 |
| 3 | competitor_shared_director | 4 | 0.17 | 0.13 | 0.25 | 0.92 |

| Hops | n | F1 | Precision | Recall | In facts |
|---:|---:|---:|---:|---:|---:|
| 1 | 25 | 0.53 | 0.52 | 0.54 | 0.59 |
| 2 | 26 | 0.66 | 0.61 | 0.88 | 1.00 |
| 3 | 20 | 0.49 | 0.45 | 0.74 | 0.97 |
| **all** | 71 | **0.57** | 0.53 | 0.72 | 0.85 |

Tokens per question: 5,217 in, 292 out. Latency p50: retrieval 2 ms, LLM 3,269 ms.
