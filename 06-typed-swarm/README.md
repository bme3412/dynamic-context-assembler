# 06 · Typed Multi-Agent Swarm

Researcher, Coder and Reviewer agents write a short supply-chain brief on one chip company from its SEC filings,
twice: once handing on typed state, once handing on prose. Drift is counted at every handoff. The full plan is in
[PLAN.md](PLAN.md).

**Status:** phase 0 done (documents, passages, search, labels). No agent or model call yet.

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

## Setup

```bash
cp .env.example .env              # set SEC_USER_AGENT to your name and contact address
uv sync --extra dev
uv run python scripts/fetch.py    # about 80 requests to EDGAR, then cached
uv run python scripts/check_labels.py
uv run pytest
```
