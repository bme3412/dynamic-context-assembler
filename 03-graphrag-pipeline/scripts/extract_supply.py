"""Second extraction pass: supply links with their kind, over 10-K chunks that use supply words.

    uv run python scripts/extract_supply.py NVDA INTC     # a pilot on some companies
    uv run python scripts/extract_supply.py               # every selected chunk (~860)
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from openai import OpenAI

from graphrag.config import PROJECT_ROOT, SETTINGS
from graphrag.extract_supply import PROMPT_VERSION, cache_path, extract_supply, selected

PRICE_IN, PRICE_OUT = 0.40, 1.60   # gpt-4.1-mini list prices, USD / 1M tokens


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("tickers", nargs="*")
    ap.add_argument("--workers", type=int, default=12)
    args = ap.parse_args()
    names = {json.loads(line)["ticker"]: json.loads(line)["company"]
             for line in (PROJECT_ROOT / "data" / "manifest.jsonl").open()}
    chunks = [c for c in map(json.loads, (PROJECT_ROOT / "data" / "chunks.jsonl").open()) if selected(c)]
    if args.tickers:
        chunks = [c for c in chunks if c["ticker"] in {t.upper() for t in args.tickers}]
    todo = [c for c in chunks if not cache_path(c["id"]).exists()]
    print(f"{len(chunks):,} selected chunks, {len(todo):,} to extract with {SETTINGS.llm_model}, {PROMPT_VERSION}",
          flush=True)
    client, t0, failed = OpenAI(max_retries=0), time.perf_counter(), 0
    with ThreadPoolExecutor(args.workers) as pool:
        futures = {pool.submit(extract_supply, c, f"Filer: {names[c['ticker']]} ({c['ticker']}) · {c['form']} · "
                                                 f"{c['section']}", client): c for c in todo}
        for f in as_completed(futures):
            try:
                f.result()
            except Exception as exc:  # noqa: BLE001 - one bad chunk is reported, the run goes on
                failed += 1
                print(f"  failed {futures[f]['id']}: {type(exc).__name__}: {str(exc)[:150]}", flush=True)
    recs = [json.loads(cache_path(c["id"]).read_text()) for c in chunks if cache_path(c["id"]).exists()]
    tin, tout = sum(r["input_tokens"] for r in recs), sum(r["output_tokens"] for r in recs)
    print(f"{len(recs):,} chunks, {sum(len(r['links']) for r in recs):,} links, {failed} failed, "
          f"{time.perf_counter() - t0:.0f}s; tokens {tin:,} in / {tout:,} out, "
          f"${(tin * PRICE_IN + tout * PRICE_OUT) / 1e6:.2f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
