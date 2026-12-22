"""Phase 3: clean text and chunks for every 10-K, proxy statement and Exhibit 21.

    uv run python scripts/chunk.py      # -> data/text/*.txt, data/chunks.jsonl, a summary

Form 3/4 filings are not chunked: they are the answer key, never pipeline input.
"""

from __future__ import annotations

import json
import random
import sys
from collections import defaultdict

from graphrag.config import PROJECT_ROOT
from graphrag.parse import chunk_document, html_to_text, tenk_sections

MANIFEST = PROJECT_ROOT / "data" / "manifest.jsonl"
TEXT_DIR = PROJECT_ROOT / "data" / "text"
CHUNKS = PROJECT_ROOT / "data" / "chunks.jsonl"
TEXT_KINDS = ("10-K", "DEF 14A", "EX-21")


def text_path(accession: str, document: str):
    return TEXT_DIR / f"{accession}__{document.rsplit('.', 1)[0]}.txt"


def main() -> int:
    rows = [json.loads(line) for line in MANIFEST.open() if json.loads(line)["kind"] in TEXT_KINDS]
    TEXT_DIR.mkdir(parents=True, exist_ok=True)
    stats = defaultdict(lambda: defaultdict(int))
    unsplit = []
    with CHUNKS.open("w") as out:
        for r in rows:
            text = html_to_text((PROJECT_ROOT / r["path"]).read_text(errors="replace"))
            text_path(r["accession"], r["document"]).write_text(text)
            if r["kind"] == "10-K" and not tenk_sections(text):
                unsplit.append(r["ticker"])
            for c in chunk_document(text, accession=r["accession"], document=r["document"],
                                    ticker=r["ticker"], form=r["form"], kind=r["kind"]):
                assert text[c.start_char:c.end_char] == c.text
                out.write(json.dumps(c.as_dict()) + "\n")
                stats[r["ticker"]][r["kind"]] += 1
                stats[r["ticker"]]["tokens"] += c.n_tokens
            print(f"{r['ticker']:5} {r['kind']:8} {len(text):8,} chars", flush=True)

    chunks = [json.loads(line) for line in CHUNKS.open()]
    total = sum(c["n_tokens"] for c in chunks)
    print(f"\n{'ticker':6} {'10-K':>6} {'proxy':>6} {'ex21':>5} {'tokens':>9}")
    for t, s in stats.items():
        print(f"{t:6} {s['10-K']:6} {s['DEF 14A']:6} {s['EX-21']:5} {s['tokens']:9,}")
    sizes = sorted(c["n_tokens"] for c in chunks)
    print(f"\n{len(chunks):,} chunks, {total:,} tokens; chunk size p10/p50/p90/max = "
          f"{sizes[len(sizes) // 10]}/{sizes[len(sizes) // 2]}/{sizes[9 * len(sizes) // 10]}/{sizes[-1]}")
    if unsplit:
        print(f"10-Ks without Item headings, chunked whole with heading labels: {', '.join(unsplit)}")
    print(f"-> {CHUNKS.relative_to(PROJECT_ROOT)}, text in {TEXT_DIR.relative_to(PROJECT_ROOT)}/")

    print("\nFive chunks at random:")
    for c in random.Random(0).sample(chunks, 5):
        print(f"--- {c['ticker']} {c['form']} · {c['section']} · {c['n_tokens']} tokens")
        print("   ", c["text"][:300].replace("\n", " ⏎ "))
    return 0


if __name__ == "__main__":
    sys.exit(main())
