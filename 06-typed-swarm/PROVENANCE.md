# Provenance of copied files

Project 06 runs nothing from another project. Its answer key is project 03's hand-labelled facts about the same
SEC filings, copied here as static data on 2026-12-23 from `03-graphrag-pipeline/gold/` as of commit `1cb86b1`
(the last commit to touch those files). Don't edit them here.

| File | What it holds | Rows | sha256 (first 12) |
|---|---|---:|---|
| `gold/supply.csv` | Supply links stated in the 10-Ks: supplier, customer, kind, filer, and the sentence each rests on | 71 | `ed699d7ed7fc` |
| `gold/competitors.csv` | Competitor links named in the 10-Ks, with the sentence and the filing's accession number | 33 | `b1bb9525b61e` |
| `gold/subsidiaries.csv` | Exhibit 21 subsidiaries and their jurisdictions, with the filing's accession number | 1,118 | `bbf7a2cfc4a8` |
| `gold/companies.csv` | The 26 companies, their CIKs and the accession numbers of their filings | 26 | `b85cada608d2` |

03's `chunk_id` column in `supply.csv` refers to 03's own chunking and is not used here. Labels are matched to this
project's passages by their sentence (`scripts/check_labels.py`).
