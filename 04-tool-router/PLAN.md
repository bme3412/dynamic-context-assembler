# Build Plan: Grammar-Constrained Tool Router

- **Brief (from the 12-projects list):** middleware enforcing context-free-grammar decoding to force 100% valid JSON/Pydantic tool calls. *Shows: you can make stochastic models output deterministic, reliable actions.*
- **The angle:** constrained decoding guarantees the output *parses*. It doesn't guarantee it's *right*. The headline this project is built to produce is of the form **"100% valid, N% correct"**, plus where the remaining errors come from.
- **The task:** answer project 03's supply-chain and geography questions with **typed tool calls** instead of free SQL. Every argument is a closed type (a ticker enum, resolved company ids, supply kinds, jurisdictions), so a misspelled company or an invented filter can't be expressed.
- **Question this project answers:** how much does each level of output enforcement buy (parse rate, valid calls, right calls, right answers), what does it cost, and what errors survive the strictest level?
- **Status (2026-12-23):** phases 0–3 done. Gold plans reproduce 03's perfect query 53/53. Dev, three runs each: free SQL 0.82 F1, strict plans 0.80 (2-hop 0.87 against 0.82), zero wrong-entity calls; 16 of strict's 19 wrong calls write a listed set of kinds as a chain. Phase 4 (semantic validators and retry) is next. §4's plan is now schema v2: one step type per operation (see README).
- **Estimated build time:** about 2 weeks, 20–25 hours, for phases 0–6. The local-model level (phase 7), the film and the front end come after.

## 1. Why build on project 03

Project 03's best method, text-to-SQL, scored 0.82 on the 31 dev supply questions and **0.68** on the 22 held-out ones (three-run means). Its misses were **silent**. Each query ran without error and returned the wrong rows:

- it filtered on words from the question (`ILIKE '%foundry%'`) that the graph doesn't store;
- it read a supply link backwards;
- it searched for a company literally named "TSMC" and got 0 rows;
- for Micron, its `kind` filter excluded memory suppliers.

Every one of those is an **argument** error that a closed type would make impossible. So 03 already gives 04 three things:

| What 04 needs | Where it comes from |
|---|---|
| Questions | 53 supply and geography questions of 11 types: `supply_questions.jsonl` (31 dev) and `supply_questions_heldout.jsonl` (22 held out) |
| Answer key | Hand-labelled `gold/supply.csv` (supply links with their sentences), `subsidiaries.csv` (Exhibit 21) and `competitors.csv`. None of it is read from the graph. |
| The correct call for every question | Each question's `gold_path`, e.g. `(NVDA)-[:COMPETES_WITH]->(c)<-[:SUPPLIER_OF]-(TSMC)`, translates directly into a tool plan (§4) |
| A baseline | 03's stored text-to-SQL runs on the same questions with the same model |
| The data | The `graphrag` schema in the shared Postgres, with its `supply` and `subsidiaries` views |

**Self-contained rule:** no imports between projects. 04 reads the `graphrag` schema **read-only** through its own small client, and copies the question and gold files into `04-tool-router/eval` and `gold` with a provenance note (03 commit, date). 03's stored results are copied too, not re-run.

## 2. Scope

### In the basic version
- A typed **query plan** (Pydantic, §4) and a deterministic executor that runs it against the graph.
- The **enforcement ladder** (§5): the same questions answered at levels 0–4 with `gpt-4.1-mini`.
- Grading of the **call** and the **answer** separately (§6).
- Two experiments (§7): unanswerable questions, and field order.
- The eval gate (§6.3), results tables, and a README in the style of 02 and 03.

### Left out of v1
- **Routing between RAG and tools.** Lookups the schema can't express ("what does NVIDIA say about foundry risk?") are RAG's job. A router that sends each question to RAG or to tools is a stretch goal (§10).
- **Board and governance questions.** The 71 original questions stay in 03; this project uses supply and geography only.
- **Dynamic tool discovery at scale** (hundreds of tools). It belongs to Stage 8 (MCP, project 08).
- A front end.

## 3. Stack

| Layer | Choice |
|---|---|
| Language / packaging | Python 3.11+, `uv`, pytest, ruff, as in 01–03 |
| Schemas | Pydantic v2. The single source of truth: JSON Schema for the API and the grammar for the local model are both generated from it. |
| Graph | The shared Postgres (`localhost:5435`), schema `graphrag`, read-only role |
| LLM (levels 0–4) | OpenAI `gpt-4.1-mini`, the same model as 03, so level 0 is a fair baseline. Configurable by env var. |
| Local model (level 5) | A small instruct model, e.g. Qwen2.5 3B Q4 on llama.cpp, decoded under a grammar with **llguidance** or **Outlines**. The machine has 8 GB of memory, so 7B models are borderline. |

## 4. The typed query plan

Rather than 11 tools, one per question type, the model emits **one plan** built from a few composable steps. Then every question is one structured output, the grammar is one grammar, and grading is one comparison.

```python
Ticker       = Literal["ADI", "AMAT", ..., "WOLF"]            # the 26 companies in the dataset
CompanyId    = Literal["org:TSMC", "org:Samsung", ..., *Ticker] # every resolved supply entity
SupplyKind   = Literal["foundry", "memory", "assembly_test", "contract_manufacturer", "distributor", "equipment"]
Jurisdiction = Literal["China", "Taiwan", "Ireland", ...]       # from Exhibit 21

class Start(BaseModel):          # where the plan begins
    company: CompanyId | None    # one company, or
    all_companies: bool = False  # all 26

class Hop(BaseModel):            # follow one kind of link
    op: Literal["hop"]
    rel: Literal["suppliers", "customers", "competitors"]
    kind: SupplyKind | None = None
    only_dataset: bool = False   # keep only the 26 companies

class Filter(BaseModel):         # keep members that ...
    op: Literal["filter"]
    has_subsidiary_in: Jurisdiction | None = None
    uses_supplier: CompanyId | None = None

class Intersect(BaseModel):      # ... and are also in another plan's result
    op: Literal["intersect"]
    other: "Plan"

class Plan(BaseModel):
    start: Start
    steps: list[Annotated[Hop | Filter | Intersect, Field(discriminator="op")]]
```

This is a draft. Phase 1 checks that all 11 types, and nothing much wider, can be expressed:

| Type | Plan |
|---|---|
| `suppliers_of` | `NVDA → hop(suppliers)` |
| `customers_of_supplier` | `TSMC → hop(customers, only_dataset)` |
| `named_customers` | `LRCX → hop(customers)` |
| `sells_to` | `TSMC → hop(suppliers, only_dataset)` |
| `competitor_uses_supplier` | `NVDA → hop(competitors) → filter(uses_supplier=TSMC)` |
| `competitor_subsidiary` | `NVDA → hop(competitors) → filter(has_subsidiary_in=China)` |
| `shared_supplier` | `NVDA → hop(suppliers) ∩ [QCOM → hop(suppliers)]` |
| `shared_supplier_competitors` | `NVDA → hop(suppliers) ∩ [NVDA → hop(competitors) → hop(suppliers)]` |
| `sells_to_suppliers_foundry` | `NVDA → hop(suppliers, kind=foundry) → hop(suppliers, only_dataset)` |
| `supplier_customer_subsidiary` | `TSMC → hop(customers, only_dataset) → filter(has_subsidiary_in=Taiwan)` |
| `subsidiary_both` | `all → filter(China) → filter(Taiwan)` |

**The executor** reads the `supply` and `subsidiaries` views and the competitor edges once, then runs plans as set operations, with no model involved. Running the gold plan for every question must reproduce 03's "perfect query" answers. That is the test that the plan language and executor are right (phase 1's exit check).

**Plan → error message.** When a plan validates but is semantically odd, the executor returns an error the model can act on, for example: "NVDA names no competitor with a supplier of kind memory." Level 4 uses these (§5).

## 5. The enforcement ladder

The questions, model and plan schema are the same at every level; only the enforcement changes.

| Level | Enforcement | Where the guarantee comes from |
|---|---|---|
| 0 | **Free SQL**: 03's text-to-SQL, stored runs | none: the baseline |
| 1 | Plan as JSON, described in the prompt, parsed after | none |
| 2 | JSON mode (`response_format: json_object`) | valid JSON, any shape |
| 3 | Strict structured outputs (`json_schema`, `strict: true`) | the provider's server-side constrained decoding: the schema, including enums |
| 4 | Level 3 plus semantic validators and a bounded retry (max 2), feeding the validator's message back | the provider, plus your checks |
| 5 | Local grammar-constrained decoding of the same schema (phase 7) | your own grammar: you can see the mask |

Two points to keep honest in the write-up:

- **Level 3 is already grammar-constrained**, just on OpenAI's servers where you can't see it. Level 5 is about **owning and observing** the mask, not about being the first to constrain.
- **Level 5 changes the model**, from `gpt-4.1-mini` to a small local one. To keep the comparison clean, the local model also runs at level 1 (unconstrained). The level 1 → 5 change on the *same* local model is the finding; comparing local level 5 with API level 3 is only a side note.

**Semantic validators (level 4)**, each a plain function:
- the plan uses a real link: the start company has at least one edge of the hopped relation;
- a `kind` filter matches at least one edge of that kind;
- an `uses_supplier` id is a supplier somewhere in the graph;
- the plan is not trivially empty (e.g. intersecting a set with itself).

## 6. Measurement

### 6.1 Per question, per level
| Metric | Meaning |
|---|---|
| Parse rate | The output is JSON |
| Schema-valid rate | It validates against `Plan` |
| **Call correct** | Its executed answer set equals the gold plan's. Plans are compared by result, because two different plans can be equivalent. |
| Call exact | It has the same structure as the gold plan (secondary; shows *how* plans differ) |
| **Answer F1** | Against the hand-labelled key, graded the same way as 03, so it's comparable with level 0 |
| Retries, input/output tokens, latency, cost | |

### 6.2 Error taxonomy (the part the headline rests on)
Every wrong-but-valid call is labelled with one of:
1. **Wrong entity**: a valid id, the wrong company (e.g. Samsung for TSMC).
2. **Wrong relation or direction**: `suppliers` instead of `customers`.
3. **Missing or extra step**: e.g. forgot `only_dataset`, added a `kind` the question didn't ask for (the Micron bug, now as a typed argument).
4. **Wrong plan shape**: e.g. a hop where an intersection was needed.
5. **Graph gap**: the call is right, but the answer is wrong because the graph is missing a link (e.g. SMIC → Microchip). This is not the router's fault, and is reported separately.

### 6.3 The eval gate
From study guide module 03: at least 30 tool-call cases, with a target of **≥95% call correct**, and the parse-failure rate reported before and after retry. The 31 dev questions are the gate. The **held-out 22 are scored once per level, at the end**, after every prompt and schema change is frozen, the same rule as 03.

Three runs per level, reported as mean and range. 03's runs varied by about ±0.02, so smaller differences are noise.

## 7. Experiments

### 7.1 Required fields make models lie
Add about 10 **unanswerable** questions to each split. Pick each by checking the graph first:
- a company outside the 26 that the graph doesn't hold ("Which suppliers does Apple name?");
- a supply kind a company doesn't have ("Which memory suppliers does Lattice name?");
- a jurisdiction no company has a subsidiary in.

Two schema variants:
- **A:** `Plan` only. The model must emit a plan, so it has to invent one.
- **B:** `Plan | NotInGraph(reason: str)`.

Measure the **fabrication rate** (a plan for an unanswerable question) and the **false refusal rate** (`NotInGraph` on an answerable one), at levels 3 and 5. This experiment is cheap and makes a standalone finding.

### 7.2 Field order: does constraining hurt reasoning?
Three variants at level 3:
- `Plan` alone
- `{reasoning: str, plan: Plan}`, with reasoning first
- free text first, then a second call that extracts the plan

Report call correct and tokens per variant. Field order is a one-line change, and the literature disagrees on its effect ("Let Me Speak Freely?", 2024), so a measured answer on a real task is worth having.

## 8. Phases

| # | Phase | Output | Exit check |
|---|---|---|---|
| 0 | Scaffold | `uv` project, read-only DB role, copied eval and gold files with provenance | `pytest` runs; the DB client reads `graphrag.supply` |
| 1 | Plan language and executor | `plan.py`, `execute.py`, `gold_plan.py` (translates `gold_path` into a `Plan`) | The gold plan for all 53 questions reproduces 03's perfect-query answers |
| 2 | Levels 1–3 | `route.py` with one function per level; `run_ladder.py` | One run of dev at each level; results files |
| 3 | Grading | `grade.py`: call correct and exact, answer F1, the error taxonomy (labelled by hand at first, then by rules where possible) | Graded tables for levels 1–3; level 0 regraded from 03's stored runs with the same grader |
| 4 | Level 4 | `validators.py`, retry loop | Parse failure before and after retry; dev gate checked |
| 5 | Experiments | §7.1 question files; §7.2 variants | Fabrication rate table; field-order table |
| 6 | Held out and write-up | One held-out run per level ×3; README with the results table, the taxonomy and limits | README numbers all read from results files |
| 7 | Level 5 (local) | `local.py`: grammar from the Pydantic schema, decoded with llguidance or Outlines; the same model unconstrained | Level 1 vs 5 on the local model; **the mask trace** per token is saved (it feeds the film) |

**Cost:** (53 + ~20) questions × 5 API setups × 3 runs × ~2k tokens on `gpt-4.1-mini` comes to well under $2. Level 5 is free but slow.

## 9. What would make the result interesting (written before running, to check against)

- Levels 3–5 parse **100%**, and level 1 doesn't. That's expected and isn't the finding.
- **The finding is the gap between "valid" and "correct"** at level 3 or higher, and which error types fill it. The prediction: wrong entity and wrong direction mostly vanish (closed types and named relations), while wrong plan shape remains (the model still has to compose).
- If level 3 beats level 0 (free SQL, 0.68 held out) by a wide margin, then **the typed interface, not the model, was 03's bottleneck**.
- If 7.1 shows a large fabrication rate under schema A, the advice is concrete: **every required field needs an honest way out.**

## 10. Stretch goals
1. **RAG-or-tools routing:** add a `LookupInText(query)` branch to the plan union, routed to 03's hybrid retriever (copied, not imported). It needs a few questions only text can answer.
2. **The film:** one question where the local model's top token for an argument was invalid (say, the start of a TSMC spelling that isn't an id), showing the grammar masking it and the forced valid token, with probabilities drawn to scale. It uses the mask trace from phase 7 and follows the trace-film skill.
3. **Expose the executor as an MCP tool** in project 08, so the typed plan becomes a protocol-level tool.
4. **A front end** in the style of 03: a question, the plan as a tree, each step's rows.

## 11. Decisions taken, and open
- **Taken:** build on 03's graph and supply questions; one composable plan rather than 11 tools; no governance questions; `gpt-4.1-mini` for the API levels.
- **Open: is level 5 in v1 or a stretch?** It's the only level that is literally the brief ("CFG decoding" where you control it). It's planned as phase 7, after the API ladder is measured, so the project has a result even if the local setup is slow on 8 GB.
- **Open: which local model and decoder.** Decide in phase 7 by a quick test: decode speed under grammar on this machine, and whether the model can emit a plan at all unconstrained (if it can't, level 1 vs 5 is a trivial comparison).
