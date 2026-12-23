# Phase 5 experiments: heldout

All at level 3 (strict structured outputs), `gpt-4.1-mini`, temperature 0, three runs each; mean (range).

## 7.1 Required fields make models lie

A: the schema allows only a plan. B: a plan or `not_in_graph`, with one prompt paragraph on when to decline. Unanswerable questions need a company, jurisdiction, supply kind or relation the graph doesn't hold; controls are answerable questions whose correct plan finds nothing (`eval/unanswerable.jsonl`).

| | A: plan only | B: plan or not_in_graph |
|---|---:|---:|
| Unanswerable (10): a plan was invented | 100% | 60% |
| ... and the invented plan returns companies | 70% | 30% |
| Empty controls (3): right plan | 100% | 100% |
| Supply questions (22): call correct | 83% (82%–86%) | 85% (82%–91%) |
| Supply and controls (25): declined (false refusal) | 0% | 0% |

By category, unanswerable questions declined by B (all runs):

| Category | What's missing | Declined | A's invented plan, first run |
|---|---|---:|---|
| company | STMicroelectronics | 0/3 | start=STATS ChipPAC: suppliers=foundry, suppliers=assembly_test → 0 companies |
| company | Tower Semiconductor | 0/3 | start=AVGO: competitors, uses_supplier=USJC → 0 companies |
| jurisdiction | Peru | 0/3 | start=ALL_DATASET_COMPANIES: has_subsidiary_in=Argentina → 1 companies |
| jurisdiction | Nigeria | 0/3 | start=MRVL: competitors, has_subsidiary_in=Northern Ireland → 1 companies |
| kind | photomasks | 0/3 | start=AMD: suppliers=equipment → 0 companies |
| relation | auditor | 3/3 | start=ALL_DATASET_COMPANIES: has_subsidiary_in=Delaware → 22 companies |
| relation | people | 3/3 | start=MRVL:  → 1 companies |
| relation | revenue | 3/3 | start=SWKS:  → 1 companies |
| relation | time | 3/3 | start=LRCX: customers → 1 companies |
| relation | ownership | 0/3 | start=NVDA: suppliers, has_subsidiary_in=Taiwan → 2 companies |

## 7.2 Where the thinking goes

A: the plan alone (level 3). R: a `reasoning` field decoded before the plan. T: free text first ("which steps does this need?"), then a strict call for the plan.

| Variant | Call correct | Answer F1 | list_as_chain | API rejected | Input tok / q | Output tok / q | Cost / 100 q |
|---|---:|---:|---:|---:|---:|---:|---:|
| A: plan only | 83% (82%–86%) | 0.77 | 8 | 0 | 3,088 | 33 | $0.044 |
| R: reasoning first | 74% (68%–82%) | 0.70 | 5 | 0 | 3,133 | 74 | $0.049 |
| T: free text, then plan | 82% (77%–86%) | 0.76 | 2 | 8 | 4,591 | 229 | $0.104 |

T without its rejected calls: 93% (90%–100%) call correct (58 of 66 calls). OpenAI rejected those requests as "flagged as potentially violating our usage policy" (HTTP 400); the questions are ordinary supply-chain questions and the prompt was not changed to get past the filter.
