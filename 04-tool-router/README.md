# 04 · Grammar-Constrained Tool Router

Answer project 03's supply-chain and geography questions with a **typed query plan** instead of free SQL, then
measure what each level of output enforcement buys. The full plan is in [PLAN.md](PLAN.md).

**Status:** phases 0 and 1 done (scaffold; plan language and executor). No model is called yet.

## What exists

- **The plan** (`src/router/plan.py`): a Pydantic model a model will emit. It starts at one company (or all 26 in
  the dataset) and applies steps: `hop` to suppliers, customers or named competitors (optionally one supply kind,
  optionally only dataset companies), `filter` by subsidiary jurisdiction or supplier used, and `intersect` with
  another plan. Every argument is a closed vocabulary frozen in `src/router/vocab.json`: 61 company ids, 91
  jurisdictions, 6 supply kinds. A misspelt company or an invented kind fails validation.
- **The executor** (`src/router/execute.py`): set operations over facts read once from 03's graph
  (`src/router/graph.py`), through a read-only database role. No model.
- **Gold plans** (`src/router/gold_plan.py`): the correct plan for each of the 53 questions, translated from
  its `gold_path`.

## Phase 1's exit check

Every gold plan, run on the graph, returns exactly the answers of 03's "perfect query" (exact traversal, no
model): **53 of 53 identical** (31 dev, 22 held out). See `results/gold_plans.md`. So the plan language can express
every question type, and the executor computes what 03 computes.

## Found on the way

- **The graph's jurisdictions are not normalised.** "China", "People Republic of China", "Shanghai", "Hong Kong,
  China (PRC)" and "Hong Kong SAR, China" are separate values, as are "Cayman Islands" and "Cayman Islands,
  B.W.I". The vocabulary keeps them as they are, so plans mean exactly what 03's ceiling computes, but a plan
  filtering on "China" misses subsidiaries filed under the other spellings. This is a fix for 03's graph, not here.
- **5 supply links have an end the answer key can't name** ("Customer A" and the like). They are left out, as in 03.

## Setup

```bash
docker compose -f ../docker-compose.yml up -d      # shared Postgres with project 03's graph
psql postgresql://postgres:postgres@localhost:5435/applied_ai -f sql/readonly_role.sql   # once
uv sync --extra dev
uv run python scripts/build_vocab.py               # src/router/vocab.json (committed; rerun if 03's graph changes)
uv run python scripts/check_gold_plans.py          # results/gold_plans.md
uv run pytest                                      # integration tests skip without Postgres
```

Files copied from project 03 (questions, answer key, 03's perfect-query answers, the entity table, name
matching) are listed with their source commit and checksums in [PROVENANCE.md](PROVENANCE.md).
