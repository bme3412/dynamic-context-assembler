# Drift and brief scores: heldout

Definitions in `src/swarm/drift.py`. Mean over runs; range across runs in brackets.

| Arm | Runs | Brief score | Research recall | Lost after research | Invented after research | Carried wrong | Counts right | Cost / task |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| typed | 1 | 0.45 | 69% (25/36) | 36% (9/25) | 0 | 14 | 2/12 | $0.123 |
| text | 1 | 0.59 | 89% (32/36) | 25% (8/32) | 7 | 2 | 2/12 | $0.047 |

Typed arm only, over 9 task runs: handoff-check issues raised 135; items dropped by an agent answering a check 20; answers cut off at the output limit 0 (complete items salvaged 0).

Brief score by template (all runs):

| Template | Typed | Text |
|---|---:|---:|
| dependence | 0.30 | 0.41 |
| shared_suppliers | 0.70 | 0.92 |
| rival_geography | 0.17 | 0.22 |
