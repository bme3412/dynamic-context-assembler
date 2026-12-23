# 04 · Grammar-Constrained Tool Router

Answer project 03's supply-chain and geography questions with a **typed query plan** instead of free SQL, then
measure what each level of output enforcement buys. The full plan is in [PLAN.md](PLAN.md).

**Status:** phases 0–4 done: plan language and executor; levels 0–4 on the 31 dev questions, three runs each, graded by one grader with every wrong call labelled. The held-out questions are untouched.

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

## Phase 4: semantic checks and retry (level 4)

Level 4 is level 3 plus checks on meaning that a JSON Schema can't hold (`src/router/validators.py`). A problem
goes back to the model as a message saying what is wrong and how to fix it, at most twice.

- **Hard checks** (always retried): `chained_kind`, a supplier or customer step with a kind straight after a step in
  the same direction (the list-as-chain error); `narrowing_intersect`, intersecting with the same steps plus a
  kind; `redundant_intersect`, intersecting with the steps already taken.
- **Soft check** (retried once; the model may confirm its plan): `empty_step`, a step that leaves no companies,
  with a hint about direction. It is soft because the graph has gaps: it holds no supplier of Microchip, so the
  right plan for one held-out question is empty after its first step. (Found by running the gold plans on the
  graph, no model output involved.)

Before any API call the checks were tested two ways: no hard check fires on any of the 53 gold plans, and replayed
on the three level-3 runs they flagged all 19 wrong calls (16 hard, 3 soft) and none of the 74 right ones.

| | Free SQL (L0) | Strict (L3) | Strict + checks + retry (L4) |
|---|---:|---:|---:|
| Call correct | 71% | 80% | **94.6%** (94–97%) |
| Answer F1 | 0.82 | 0.80 | **0.95** (0.94–0.96) |
| 1-hop F1 / 2-hop F1 | 0.82 / 0.82 | 0.77 / 0.87 | 1.00 / 0.82 |
| Input tokens / q | 1,530 | 3,090 | 3,890 |
| Cost / 100 q | $0.079 | $0.046 | $0.053 |

What the retries did, over 93 calls (three runs):
- **16 first plans were wrong and one retry fixed every one.** All 16 were list-as-chain.
- **No right first plan was changed.** 74 calls had no issue and weren't retried.
- **5 calls stay wrong.** s026 ("companies that name one of NVIDIA's foundries as a customer"), all three runs:
  the empty-step message comes back twice, the model rearranges directions and never lands on the right plan.
  s024, two runs: `only_dataset` set on a shared-suppliers question; the plan is valid, non-empty and plausible, so
  no check can see it (L3 got s024 right in all three runs: this is run-to-run variance, and it is why 2-hop F1 dips).
- **The soft check never ended in a confirmation:** the model always changed the plan.

**The study guide's gate (≥95% call correct on 30+ cases) is missed by one call:** 88 of 93 is 94.6%. Parse
failures are 0% before and after retry; schema-invalid plans are 0% from level 3 up.

## Phase 3: levels 0–3 on dev, three runs each

Level 0 is project 03's free text-to-SQL, its three stored dev runs regraded here (`scripts/import_level0.py`). Its
answers are names, mapped to ids by the same rule the graph loader uses, so every level is graded by id with one
grader. The id grader agrees with 03's on every row but one: on s002 SQL returned UMC under two spellings, which 03
counts as a wrong extra answer and the id grader as one company (0.923 against 0.857; the dev mean moves 0.002).
Full table: `results/ladder_dev.md`.

| Level | Enforcement | Schema-valid | Call correct | Answer F1 | 1-hop F1 | 2-hop F1 | Cost / 100 q |
|---|---|---:|---:|---:|---:|---:|---:|
| 0 | free SQL (03) | (query ran) 100% | 71% (68–77%) | 0.82 (0.79–0.87) | 0.82 | 0.82 | $0.079 |
| 1 | format in the prompt | 97% | 58% (55–61%) | 0.58 (0.54–0.62) | 0.47 | 0.84 | $0.035 |
| 2 | JSON mode | 97% | 56% (55–58%) | 0.55 (0.54–0.57) | 0.44 | 0.83 | $0.033 |
| 3 | strict structured outputs | **100%** | **80%** (74–84%) | 0.80 (0.73–0.85) | 0.77 | **0.87** | $0.046 |

Why the calls went wrong, summed over the three runs (`src/router/taxonomy.py`, rules, tested on real cases):

| Label | L1 | L2 | L3 |
|---|---:|---:|---:|
| invalid | 3 | 3 | 0 |
| list_as_chain | 26 | 28 | **16** |
| wrong_shape | 9 | 8 | 3 |
| wrong_direction, wrong_argument, extra_step | 1 | 2 | 0 |
| wrong_entity | 0 | 0 | **0** |
| graph_gap (right call, the graph is short) | 6 | 6 | 6 |

What it shows:
- **Strict structured outputs are the only enforcement that matters here.** JSON mode is no better than asking.
- **No call named the wrong company at any level.** The closed vocabulary removed the error class that broke 03's
  SQL (a "TSMC" that matched nothing). What is left is valid and wrong.
- **One error is most of what's left:** 16 of L3's 19 wrong calls write a question's list of kinds ("suppliers,
  foundries, memory makers…") as a chain of hops, despite a prompt line saying not to. All are 1-hop questions,
  which is why plans trail SQL on 1-hop (0.77 against 0.82). SQL makes the same misreading (`kind IN ('foundry',
  'memory', …)`), but SQL can express a union, so its version of the mistake loses a few answers, not all of them.
- **On 2-hop questions typed plans beat free SQL** (0.87 against 0.82; 30 of 33 multi-step calls right against 27):
  composition is where the typed steps help.
- **Strict plans cost less than SQL per question** ($0.046 against $0.079 per 100), even with 66% more input
  tokens: a plan is 37 output tokens, a query 112, and SQL sometimes retries.
- **Temperature 0 is not deterministic:** level 3's call accuracy ranged 74–84% over three identical runs.
- **The two graph gaps are 03's:** s027 and s031 are the two dev questions where 03's perfect query scores below 1.

## Phase 2: levels 1–3 on dev (first run)

Same prompt (`src/router/prompt.py`), `gpt-4.1-mini` at temperature 0; only the enforcement changes
(`src/router/route.py`). Full table: `results/ladder_dev.md`; every reply and grade: `results/ladder/`.

| Level | Enforcement | Schema-valid | Call correct | Answer F1 | Input tokens / q | Cost / 100 q |
|---|---|---:|---:|---:|---:|---:|
| 1 | format described in the prompt | 97% | 61% | 0.62 | 1,859 | $0.037 |
| 2 | JSON mode | 97% | 55% | 0.54 | 1,859 | $0.033 |
| 3 | strict structured outputs | **100%** | **84%** | **0.85** | 3,090 | $0.050 |

For reference, 03's free SQL (level 0) averaged 0.82 on these dev questions over three runs; it is regraded with the
same grader in phase 3.

- **JSON mode buys nothing here.** Every level-1 reply already parsed. Both invalid plans at levels 1–2 are the
  same error: `"GF"`, an alias, where the id is `GlobalFoundries`. Strict mode makes that impossible.
- **Strict mode costs 1,231 more input tokens per question** (+66%): the API adds the schema, enums included, to
  the prompt.
- **What survives strict mode is valid and wrong.** 4 of the 5 wrong calls write a question's list ("suppliers,
  foundries, memory makers…", "customers or distributors") as a chain of hops, one per kind, although the prompt
  says a list means one step with kind null. The fifth reads a direction backwards ("companies that name one of
  NVIDIA's foundries as a customer"). Levels 1–2 make the same two mistakes more often.
- **One run each:** differences of a few questions between levels 1 and 2 are within noise. Repeats come with
  phase 3.

### Schema v1 → v2: rules the decoder can't see

The first schema had a generic `hop` and a two-field `filter`, with "set exactly one condition" and "no kind on
competitors" checked by Pydantic validators. Strict mode enforces the JSON Schema only, so it let through 2 of 31
plans that broke those rules (`results/ladder/v1/`). Schema v2 gives each step its own type
(`suppliers`, `customers`, `competitors`, `has_subsidiary_in`, `uses_supplier`, `intersect`), so every rule is in the
schema and an invalid plan can't be decoded. In the same change the prompt gained the line 03's SQL prompt already
had: a question about suppliers in general, or listing several kinds, means every kind.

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
