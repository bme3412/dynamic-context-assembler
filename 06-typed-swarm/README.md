# 06 · Typed Multi-Agent Swarm

Researcher, Coder and Reviewer agents write a short supply-chain brief on one chip company from its SEC filings,
twice: once handing on typed state, once handing on prose. Drift is counted at every handoff. The full plan is in
[PLAN.md](PLAN.md).

**Status:** phases 0–2 done (documents and labels; typed state, tasks and gold case files; handoff checks). No agent or model call yet.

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
