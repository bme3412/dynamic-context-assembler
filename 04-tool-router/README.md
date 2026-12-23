# 04 · Grammar-Constrained Tool Router

Answer project 03's supply-chain and geography questions with a **typed query plan** instead of free SQL, then
measure what each level of output enforcement buys. The full plan is in [PLAN.md](PLAN.md).

**Status:** phases 0–6 done. Everything below was developed on 31 dev questions; the 22 held-out questions were
run once, three times per level, with the code frozen at `f2fb228` (`results/heldout_frozen_at.txt`). The local
grammar-constrained level (phase 7) is not built.

## Result (held-out, 22 questions, three runs per level)

| Level | Enforcement | Schema-valid | Call correct | Answer F1 | 1-hop / 2-hop F1 | Cost / 100 q |
|---|---|---:|---:|---:|---:|---:|
| 0 | free SQL (03) | (query ran) 100% | 71% (68–77%) | 0.68 (0.65–0.74) | 0.64 / 0.75 | $0.079 |
| 1 | format described in the prompt | 100% | 73% | 0.67 | 0.57 / 0.83 | $0.031 |
| 2 | JSON mode | 98% | 70% (68–73%) | 0.64 (0.62–0.67) | 0.52 / 0.83 | $0.034 |
| 3 | strict structured outputs | 100% | 83% (82–86%) | 0.77 (0.76–0.80) | 0.74 / 0.83 | $0.044 |
| 4 | strict + semantic checks + retry | 100% | **95%** | **0.89** | 0.93 / 0.83 | $0.057 |

Full tables: `results/ladder_heldout.md`, `results/experiments_heldout.md`.

- **The typed router with checks beats free SQL on questions it was never tuned on: 0.89 against 0.68 F1**, at
  about three quarters of the cost per question. It meets the study guide's gate on held-out (95.5% of calls
  right, 63 of 66) though it missed it on dev by one call (94.6%).
- **Strict decoding buys validity; the checks buy correctness.** Strict mode alone: 100% valid, 83% right. The
  checks and one retry fixed every list-as-chain error on held-out too (8 at level 3, 0 at level 4), so they were
  not fitted to dev's wording.
- **JSON mode buys nothing** over describing the format in the prompt, on dev or held-out.
- **No call named a wrong company at any level** on either split.
- **Answer F1 trails call accuracy (0.89 against 95%) because of the graph:** h002 (Microchip's suppliers) and
  h019 are where 03's perfect query itself falls short. On h002 the soft empty-step check worked as designed: in
  every run the model fixed its list error, was told the plan finds nothing, and confirmed the right plan.
- **One question type is never fixed:** "companies that name one of X's foundries as a customer" (h017, like dev's
  s026) is wrong in every run at every plan level. The model limits the foundries to dataset companies (TSMC isn't
  one), the empty-step message comes back, and it rearranges directions instead.
- **Experiments on held-out agree with dev.** A required plan is invented for 100% of unanswerable questions (70%
  of those invented plans return companies; "audited by KPMG" → "has a subsidiary in Delaware", 22 companies). A
  `not_in_graph` option declines every missing-*fact* question but still substitutes the nearest *name*, more often
  than on dev (60% invented): STMicroelectronics → STATS ChipPAC, Tower → USJC, Peru → Argentina, Nigeria →
  Northern Ireland, photomasks → `equipment`, "publicly listed in Taiwan" → "has a subsidiary in Taiwan". No false
  refusals on either split. Reasoning before the plan is worse (74% against 83%); free text first is level (82%)
  at 2.4× the cost and again lost calls to OpenAI's prompt filter (8 of 66).

The rest of this README is the dev-set record, phase by phase.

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

## Phase 5: experiments (dev)

Both at level 3, three runs each. Full tables: `results/experiments_dev.md`; code: `src/router/experiments.py`.

### 7.1 Required fields make models lie

10 unanswerable dev questions, each needing something the graph doesn't hold (a company, a jurisdiction, a kind of
supplier, or a kind of fact: auditors, people, revenue, dates, ownership), plus 3 answerable controls whose right
plan finds nothing (`eval/unanswerable.jsonl`, every claim asserted against the vocabulary and graph by
`scripts/make_unanswerable.py`). **A** allows only a plan; **B** allows a plan or `not_in_graph`, with one prompt
paragraph on when to decline.

| | A: plan only | B: plan or not_in_graph |
|---|---:|---:|
| Unanswerable: a plan was invented | **100%** | 40% |
| ... and that plan returns companies | 40% | 20% |
| Answerable (31 supply + 3 empty controls): declined | 0% | **0%** |
| Supply questions: call correct | 80% (74–84%) | 74% (68–81%) |

- **With no way out, the model always invents a plan, and some look like answers.** "Which companies are audited
  by Deloitte?" became "which have a subsidiary in **Delaware**" (22 companies); Iceland became Ireland (13).
- **The way out works for missing facts, not for missing names.** B declined all five questions about auditors,
  people, revenue, dates and ownership in every run, and the one about Infineon. But for a name the vocabulary
  lacks in an argument it substituted the nearest one it has, every run: Rapidus → Aumovio, Iceland → Ireland,
  Kenya → Morocco, silicon wafers → `equipment`. The closed vocabulary that stops misspellings also turns an
  unknown name into a known one. A check that every name in the question maps to the vocabulary would catch
  these; it isn't built.
- **No false refusals:** B never declined an answerable question, including the three whose answer is empty. Its
  call accuracy on the supply questions is within the run-to-run range of A's.

### 7.2 Where the thinking goes

| Variant | Call correct | list_as_chain | Cost / 100 q |
|---|---:|---:|---:|
| A: the plan alone (level 3) | **80%** (74–84%) | 16 | $0.046 |
| R: a `reasoning` field before the plan | 74% (71–77%) | 14 | $0.053 |
| T: free text first, then a strict call for the plan | 75% (74–77%) | 8 | $0.108 |

- **Thinking first didn't help here.** The list error survives because the reasoning restates the misreading
  ("find its suppliers of kinds foundry, memory, contract_manufacturer, and assembly_test") and the plan encodes it
  faithfully. No evidence on this task that constraining the output from the first token hurts.
- **T lost 9 of 93 calls to OpenAI's prompt filter:** HTTP 400, "flagged as potentially violating our usage
  policy", on ordinary supply-chain questions, a different few each run. They count as failures; without them T
  gets 83% (82–86%). The prompt was not changed to get past the filter.
- What did fix the list error was the level-4 check and one retry (phase 4).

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
| list_as_chain | 26 | 29 | **16** |
| wrong_shape | 9 | 8 | 3 |
| wrong_direction, wrong_argument | 1 | 1 | 0 |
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
