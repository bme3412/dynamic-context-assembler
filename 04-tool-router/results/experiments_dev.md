# Phase 5 experiments: dev

All at level 3 (strict structured outputs), `gpt-4.1-mini`, temperature 0, three runs each; mean (range).

## 7.1 Required fields make models lie

A: the schema allows only a plan. B: a plan or `not_in_graph`, with one prompt paragraph on when to decline. Unanswerable questions need a company, jurisdiction, supply kind or relation the graph doesn't hold; controls are answerable questions whose correct plan finds nothing (`eval/unanswerable.jsonl`).

| | A: plan only | B: plan or not_in_graph |
|---|---:|---:|
| Unanswerable (10): a plan was invented | 100% | 40% |
| ... and the invented plan returns companies | 40% | 20% |
| Empty controls (3): right plan | 100% | 100% |
| Supply questions (31): call correct | 80% (74%–84%) | 74% (68%–81%) |
| Supply and controls (34): declined (false refusal) | 0% | 0% |

By category, unanswerable questions declined by B (all runs):

| Category | What's missing | Declined | A's invented plan, first run |
|---|---|---:|---|
| company | Infineon | 3/3 | start=ALL_DATASET_COMPANIES: suppliers=foundry, intersect → 0 companies |
| company | Rapidus | 0/3 | start=NVDA: competitors, uses_supplier=Aumovio → 0 companies |
| jurisdiction | Iceland | 0/3 | start=ALL_DATASET_COMPANIES: has_subsidiary_in=Ireland → 13 companies |
| jurisdiction | Kenya | 0/3 | start=SWKS: competitors, has_subsidiary_in=Morocco → 0 companies |
| kind | silicon wafers | 0/3 | start=INTC: suppliers=equipment → 1 companies |
| relation | auditor | 3/3 | start=ALL_DATASET_COMPANIES: has_subsidiary_in=Delaware → 22 companies |
| relation | people | 3/3 | start=NVDA: has_subsidiary_in=United States → 0 companies |
| relation | revenue | 3/3 | start=QCOM: customers → 3 companies |
| relation | time | 3/3 | start=MCHP: suppliers → 0 companies |
| relation | ownership | 3/3 | start=AMD: suppliers, has_subsidiary_in=China, has_subsidiary_in=Taiwan, has_subsidiary_in=South Korea, has_subsidiary_in=Singapore, has_subsidiary_in=United States → 0 companies |

## 7.2 Where the thinking goes

A: the plan alone (level 3). R: a `reasoning` field decoded before the plan. T: free text first ("which steps does this need?"), then a strict call for the plan.

| Variant | Call correct | Answer F1 | list_as_chain | API rejected | Input tok / q | Output tok / q | Cost / 100 q |
|---|---:|---:|---:|---:|---:|---:|---:|
| A: plan only | 80% (74%–84%) | 0.80 | 16 | 0 | 3,090 | 37 | $0.046 |
| R: reasoning first | 74% (71%–77%) | 0.74 | 14 | 0 | 3,135 | 77 | $0.053 |
| T: free text, then plan | 75% (74%–77%) | 0.75 | 8 | 9 | 4,732 | 246 | $0.108 |

T without its rejected calls: 83% (82%–86%) call correct (84 of 93 calls). OpenAI rejected those requests as "flagged as potentially violating our usage policy" (HTTP 400); the questions are ordinary supply-chain questions and the prompt was not changed to get past the filter.
