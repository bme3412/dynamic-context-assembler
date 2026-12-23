# Provenance of copied files

Projects don't import each other, so the files 04 needs from project 03 are copied here, not linked.
Copied on 2026-12-23 from `03-graphrag-pipeline` at commit `8e0430e`. Don't edit them here: regenerate them in 03 and copy them again.

| File here | From 03 | What it is | sha256 (first 12) |
|---|---|---|---|
| `eval/supply_questions.jsonl` | `eval/supply_questions.jsonl` | 31 dev supply and geography questions, with answers and `gold_path` | `0282aa5504da` |
| `eval/supply_questions_heldout.jsonl` | `eval/supply_questions_heldout.jsonl` | 22 held-out questions | `b423def0a009` |
| `gold/supply.csv` | `gold/supply.csv` | Hand-labelled supply links, each with its 10-K sentence | `ed699d7ed7fc` |
| `gold/subsidiaries.csv` | `gold/subsidiaries.csv` | Exhibit 21 subsidiaries and jurisdictions | `bbf7a2cfc4a8` |
| `gold/competitors.csv` | `gold/competitors.csv` | Hand-labelled competitor links | `b1bb9525b61e` |
| `gold/companies.csv` | `gold/companies.csv` | The 26 companies in the dataset (ticker, CIK, EDGAR name) | `b85cada608d2` |
| `reference/supply_ceiling.jsonl` | `results/supply_ceiling.jsonl` | 03's "perfect query" answers on dev: exact traversal, no model | `0df8aaa3b242` |
| `reference/supply_ceiling_heldout.jsonl` | `results/supply_ceiling_heldout.jsonl` | The same on held-out | `5c88946210db` |
| `reference/level0/sql_supply_v3{,_r2,_r3}.jsonl` | `results/` (same names) | Level 0: 03's three stored text-to-SQL runs on dev | `926f51660de2`, `5c2a93977f75`, `d2c665cdd135` |
| `reference/level0/sql_heldout_after{,_r2,_r3}.jsonl` | `results/` (same names) | Level 0 on held-out; graded only in phase 6 | `f19713a2f81d`, `ee4867464373`, `d368587ff564` |

Copied code, adapted rather than imported:

- `src/router/entities.py`: the `ENTITIES` table from 03's `src/graphrag/supply_entities.py` (display name and aliases of every company the supply questions name).
- `src/router/names.py`: `company_key`, `fold` and `name_matches` from 03's `gold.py`, `text.py` and `evaluate.py`, used to map graph entities onto the answer key's ids the same way 03's ceiling does.

The graph itself is not copied. It is read, through a read-only role, from the `graphrag` schema in the shared Postgres (`../docker-compose.yml`).
