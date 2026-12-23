# 06 · Typed Multi-Agent Swarm

Researcher, Coder and Reviewer agents write a short supply-chain brief on one chip company from its SEC filings,
twice: once handing on typed state, once handing on prose. Drift is counted at every handoff. The full plan is in
[PLAN.md](PLAN.md).

**Status:** phases 0–5 and the held-out run done, within a $10 budget. Planted bugs and telephone rounds (phase 6)
are not run. The held-out tasks were run once, with the code frozen at `ac01cae` (`results/heldout_frozen_at.txt`).

## Result

**On this task, passing typed state between agents did not beat passing prose.** The same three `gpt-4.1-mini`
agents, tools and task text; only the handoffs differ (`results/drift_dev.md`, `results/drift_heldout.md`):

| | Dev typed | Dev text | Held-out typed | Held-out text |
|---|---:|---:|---:|---:|
| Runs × tasks | 2 × 21 | 2 × 21 | 1 × 9 | 1 × 9 |
| **Brief score** | 0.59 (0.53–0.66) | **0.69** (0.67–0.70) | 0.45 | **0.59** |
| Answer companies the Researcher handed on | 65% | 77% | 69% | 89% |
| Lost between research and brief | 18% | 14% | 36% | 25% |
| **Wrong companies invented after research** | **2** | 13 | **0** | 7 |
| Wrong companies carried from research | 16 | 31 | 14 | 2 |
| Counts right | 15/54 | 15/54 | 2/12 | 2/12 |
| Cost per task | $0.093 | **$0.042** | $0.123 | **$0.047** |

- **Typed state stops invention.** After research, the typed agents introduced 2 wrong companies on dev and none on
  held-out; the prose agents 13 and 7. Closed ids, verbatim quotes and findings that must cite their sources do
  what they are for.
- **It does not stop loss.** A fact the Researcher found is as likely or more likely to miss the typed brief (18%
  and 36%) as the prose one (14% and 25%). Typing guarantees a fact's form, not that the next agent uses it.
- **The typed format costs at research.** The typed Researcher hands on fewer of the right companies (65% against
  77% on dev) at twice the cost. Its checks raised 384 issues over 42 dev runs; agents answered a check by
  deleting the item 24 times on dev and 20 times on held-out; three answers ran away to the output limit.
- **Typed runs vary more:** 0.53 and 0.66 on identical dev settings, against 0.67 and 0.70 for prose.
- **Caveat in prose's favour:** for the text arm, "handed on" means named anywhere in the Researcher's prose, so
  its recall is overstated. The brief score has no such bias, and prose leads there on both splits.
- **Small:** 30 tasks, one model, one held-out run of 9 tasks.

Standalone: nothing from another project runs here. The answer key is project 03's hand-labelled facts about the
same filings, copied as static data ([PROVENANCE.md](PROVENANCE.md)).

## Phase 0: documents, search and labels

- `scripts/fetch.py` downloads each company's latest 10-K and Exhibit 21 from EDGAR by the accession numbers in
  `gold/companies.csv` (cached in `data/raw`, git-ignored), turns the HTML into text and splits it into passages:
  whole paragraphs of about 220 words, never overlapping, each with its 10-K Item and character offsets.
  **26 companies, 52 documents, 8,804 passages** (8,756 from 10-Ks).
- `src/swarm/search.py`: BM25 over the passages, filterable by company, form and Item.
- `scripts/check_labels.py` (phase 0's exit check, `results/labels.md`):
  - **All 71 supply and 33 competitor sentences are found** in the filer's 10-K passages; one Qualcomm sentence
    is in two passages because the 10-K prints it twice.
  - **All 1,118 subsidiaries are found** in their company's Exhibit 21.
  - Matching needed two allowances, both from how the labels were written (`src/swarm/labels.py`): a "..." cut or
    " | " table break inside a quote, and Exhibit 21 names whose bracketed parts or footnote digits differ.
  - **Search recall:** two plain queries per company (one about suppliers, one about customers) return 64% of the
    labelled supply passages in their top 8; one query returns 89% of the competitor passages. The Researcher will
    search more than once, and its recall is measured on its own so search misses aren't counted as drift.
    Embeddings would be added only if the Researcher's measured recall turns out to limit the comparison.

## Phase 1: typed state, tasks and gold case files

- `src/swarm/state.py`: the `CaseFile` and its parts (`Claim`, `Computation`, `Verdict`, `Finding`), built only
  from `Delta`s. Merging is append-only: ids must be new, and a fix `supersedes` an older item, which stays in the
  history. Every name comes from a closed list (`src/swarm/vocab.json`: 61 companies, 88 jurisdictions, 7 supply
  kinds) or is an explicit `NotFound`.
- `src/swarm/db.py`: the claims as SQLite tables for the Coder, queried read-only, one SELECT at a time.
- `src/swarm/score.py`: findings against a key, F1 for company lists and exact match for counts.
- `scripts/make_tasks.py` writes **30 tasks** (`tasks/`): 9 *dependence*, 13 *shared_suppliers* (pairs of
  companies) and 8 *rival_geography*; **21 dev, 9 held out** (every third task in each template). Each task's
  answer key is computed from the labels with set operations. Its gold case file is built the way the swarm must
  build one: claims tied to the passages holding their sentences, SQL over those claims, findings from the query
  results. **All 30 gold case files score 1.0 against their keys.**

## Phase 2: handoff checks

`src/swarm/checks.py` runs when a delta is merged and returns, for each problem, a message to the agent that should
fix it:

| Check | Fires when | Goes to |
|---|---|---|
| `quote_not_in_passage` | a claim's quote isn't in its passage | Researcher |
| `unknown_passage` | the cited passage doesn't exist | Researcher |
| `wrong_filing` | the passage isn't from a filing of a company the claim names (the right 10-K, or the Exhibit 21) | Researcher |
| `unknown_id` | a computation, finding or verdict cites an id that isn't in the case file | Coder / Reviewer |
| `stale_result` | a computation's stored result differs from re-running its query, or the query fails | Coder |
| `unsupported_finding` | a finding names a company, or a count, that none of its sources contains | Reviewer |
| `constraint_broken` | a task constraint fails: a non-dataset company, a joint venture used as a supply link, another jurisdiction | Researcher / Reviewer |

**None fires on any of the 30 gold case files, and each fires on a copy broken its way** (`tests/test_checks.py`,
16 tests in all). The joint-venture case uses NXP's real 10-K sentence about its "internal and joint venture wafer
manufacturing operations".

## Phase 3: the typed arm

Three `gpt-4.1-mini` agents (temperature 0, strict structured outputs) run by `src/swarm/orchestrate.py`:
Researcher (tools `search`, `read`) → Coder (tool `sql`, run in a separate read-only process,
`src/swarm/sandbox.py`) → Reviewer (`search`, `read`), with up to two fix rounds when the Reviewer sends work back.
Every delta is checked before it merges; problems go back to its author at most twice, and the last answer that
validated is merged with its remaining problems logged.

**First dev run (21 tasks, one run): mean brief score 0.60, $1.81.** By template: shared suppliers 0.84,
dependence 0.47, rival geography 0.38. Handoff checks fired 174 times: paraphrased quotes 90, findings naming
companies or counts no source contains 49, ids that don't exist 28, wrong filings 3, a failing query 1.

What it took to get there, all of it shared by both arms and made on dev questions only:
- **Task specs that say how to fill each finding**, and a short research recipe per brief: `gpt-4.1-mini` did not
  plan multi-step research on its own (it searched NVIDIA's 10-K 14 times for foundry customers instead of the
  other companies' filings).
- **A search tool that pages instead of repeating**, and refuses filters that aren't tickers.
- **One claim type per relation**, so strict decoding enforces which fields a claim has. The first version kept
  that rule in a Python validator, which strict mode can't see; the Researcher broke it and lost every claim
  (project 04's lesson, met again).
- **Robust merging**: the first complete JSON object is used when strict mode appends stray text (5 times in this
  run); the last valid answer is kept when a retry fails; an API rejection (OpenAI's prompt filter, a false
  positive on these questions) is a failed turn, not a crash. The run before these fixes scored 0.35, mostly from
  tasks that lost every claim; it is kept in `results/typed/broken_pipeline/`.

## Phase 4: the text arm, and a first comparison (dev, two runs per arm)

`src/swarm/text_arm.py`: the same agents, tools and task text, handing on prose. The Coder gets the Researcher's
prose and a database holding only the company list, so it writes the facts into its queries itself. The Reviewer
ends with one `FINDING | ...` line per finding, graded by mapping names to ids (`src/swarm/aliases.py`).
Drift is scored the same way in both arms (`src/swarm/drift.py`, `scripts/drift_report.py`).

First comparison, before the fixes below (`results/drift_dev.md`):

| | Typed | Text |
|---|---:|---:|
| Brief score | 0.61 | 0.69 |
| Answer companies handed on by the Researcher | 64% | 77% |
| Lost between research and brief | 19% | 14% |
| Wrong companies invented after research | 4 | 13 |
| Cost per task | $0.087 | $0.042 |

Reading the logs showed this comparison is unfair to the typed arm in two ways, both fixed and not yet re-run:
- **All-or-nothing retries.** A failing quote put the whole answer up for retry, and the Researcher once answered a
  retry with no claims at all, which passes every check. Claims and computations now merge item by item: what
  passes is kept, failing items go back alone, and a failing item a retry leaves out is counted as dropped.
- **Runaway output.** The typed Researcher sometimes generates JSON until the output limit (8,000, then 16,000
  tokens), losing the answer. A ceiling on claims per answer is the next fix; raising the limit only made it slower.

## Setup

```bash
cp .env.example .env              # set SEC_USER_AGENT to your name and contact address
uv sync --extra dev
uv run python scripts/fetch.py    # about 80 requests to EDGAR, then cached
uv run python scripts/check_labels.py
uv run python scripts/build_vocab.py    # src/swarm/vocab.json (committed)
uv run python scripts/make_tasks.py     # tasks/ (committed)
uv run pytest
```
