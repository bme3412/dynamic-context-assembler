# Local graph search

Link the question to corpus companies, expand up to 3 hops, facts to `gpt-4.1-mini`. 71 questions; mean over questions.

**In facts** is the share of gold answers named somewhere in the facts given to the model.

| Hops | Type | n | F1 | Precision | Recall | In facts |
|---:|---|---:|---:|---:|---:|---:|
| 1 | board | 10 | 0.93 | 0.90 | 0.97 | 0.98 |
| 1 | officer | 5 | 0.80 | 0.80 | 0.80 | 1.00 |
| 1 | lookup_consultant | 6 | 0.00 | 0.00 | 0.00 | 0.00 |
| 1 | lookup_solicitor | 4 | 0.00 | 0.00 | 0.00 | 0.00 |
| 2 | shared_director | 10 | 0.54 | 0.44 | 0.90 | 1.00 |
| 2 | officer_on_board | 6 | 0.51 | 0.41 | 0.83 | 1.00 |
| 2 | subsidiary | 10 | 0.87 | 0.93 | 0.85 | 1.00 |
| 3 | director_elsewhere_subsidiary | 10 | 0.47 | 0.45 | 0.60 | 1.00 |
| 3 | competitor_director_elsewhere | 6 | 0.37 | 0.32 | 0.96 | 0.96 |
| 3 | competitor_shared_director | 4 | 0.16 | 0.11 | 0.27 | 0.92 |

| Hops | n | F1 | Precision | Recall | In facts |
|---:|---:|---:|---:|---:|---:|
| 1 | 25 | 0.53 | 0.52 | 0.55 | 0.59 |
| 2 | 26 | 0.66 | 0.62 | 0.87 | 1.00 |
| 3 | 20 | 0.38 | 0.34 | 0.64 | 0.97 |
| **all** | 71 | **0.53** | 0.51 | 0.69 | 0.85 |

Tokens per question: 5,217 in, 267 out. Latency p50: retrieval 3 ms, LLM 3,357 ms.
