# Drift and brief scores: dev

Definitions in `src/swarm/drift.py`. Mean over runs; range across runs in brackets.

| Arm | Runs | Brief score | Research recall | Lost after research | Invented after research | Carried wrong | Counts right | Cost / task |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| typed | 2 | 0.59 (0.53–0.66) | 65% (157/242) | 18% (29/157) | 2 | 16 | 15/54 | $0.093 |
| text | 2 | 0.69 (0.67–0.70) | 77% (187/242) | 14% (26/187) | 13 | 31 | 15/54 | $0.042 |

Typed arm only, over 42 task runs: handoff-check issues raised 384; items dropped by an agent answering a check 24; answers cut off at the output limit 3 (complete items salvaged 1).

Brief score by template (all runs):

| Template | Typed | Text |
|---|---:|---:|
| dependence | 0.55 | 0.68 |
| shared_suppliers | 0.72 | 0.93 |
| rival_geography | 0.44 | 0.33 |
