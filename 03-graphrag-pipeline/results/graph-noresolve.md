# Local graph search, no entity resolution

As graph search, but people keyed by the exact string extracted; facts to `gpt-4.1-mini`. 71 questions; mean over questions.

**In facts** is the share of gold answers named somewhere in the facts given to the model.

| Hops | Type | n | F1 | Precision | Recall | In facts |
|---:|---|---:|---:|---:|---:|---:|
| 1 | board | 10 | 0.84 | 0.77 | 0.94 | 0.98 |
| 1 | officer | 5 | 0.73 | 0.70 | 0.80 | 1.00 |
| 1 | lookup_consultant | 6 | 0.00 | 0.00 | 0.00 | 0.00 |
| 1 | lookup_solicitor | 4 | 0.00 | 0.00 | 0.00 | 0.00 |
| 2 | shared_director | 10 | 0.60 | 0.50 | 0.95 | 1.00 |
| 2 | officer_on_board | 6 | 0.51 | 0.40 | 0.83 | 1.00 |
| 2 | subsidiary | 10 | 0.89 | 0.90 | 0.92 | 1.00 |
| 3 | director_elsewhere_subsidiary | 10 | 0.62 | 0.58 | 0.80 | 1.00 |
| 3 | competitor_director_elsewhere | 6 | 0.18 | 0.12 | 0.71 | 0.96 |
| 3 | competitor_shared_director | 4 | 0.14 | 0.12 | 0.17 | 0.92 |

| Hops | n | F1 | Precision | Recall | In facts |
|---:|---:|---:|---:|---:|---:|
| 1 | 25 | 0.48 | 0.45 | 0.54 | 0.59 |
| 2 | 26 | 0.69 | 0.63 | 0.91 | 1.00 |
| 3 | 20 | 0.39 | 0.35 | 0.65 | 0.97 |
| **all** | 71 | **0.53** | 0.49 | 0.70 | 0.85 |

Tokens per question: 5,707 in, 318 out. Latency p50: retrieval 2 ms, LLM 3,583 ms.
