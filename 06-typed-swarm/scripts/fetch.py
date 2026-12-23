"""Phase 0, step 1: download each company's 10-K and Exhibit 21 by the accession numbers in gold/companies.csv,
then build the passages -> data/passages.jsonl.

    uv run python scripts/fetch.py
"""

from __future__ import annotations

import csv
import json

from swarm.config import GOLD, PASSAGES
from swarm.edgar import Edgar
from swarm.text import html_to_text, passages


def main() -> None:
    companies = list(csv.DictReader((GOLD / "companies.csv").open()))
    edgar, out, missing = Edgar(), [], []
    for c in companies:
        docs = edgar.fetch(c["cik"], c["10k_accession"])
        for form in ("10-K", "EX-21"):
            if form not in docs:
                missing.append((c["ticker"], form))
                continue
            text = html_to_text(docs[form].read_bytes())
            ps = passages(text, c["ticker"], form, c["10k_accession"])
            out += ps
            print(f"{c['ticker']:5} {form:6} {len(text):>9,} chars  {len(ps):>4} passages")
    PASSAGES.write_text("".join(json.dumps(p) + "\n" for p in out))
    print(f"{len(out):,} passages -> {PASSAGES.name}; missing: {missing or 'none'}")


if __name__ == "__main__":
    main()
