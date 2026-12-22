"""Phase 5: run LLM extraction over chunks, in parallel, with caching.

    uv run python scripts/extract.py LRCX KLAC        # a pilot on two companies
    uv run python scripts/extract.py                  # every chunk
    uv run python scripts/extract.py --workers 16

Prints tokens and an estimated cost at the prices given (USD per million tokens).
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from openai import OpenAI

from graphrag.config import PROJECT_ROOT, SETTINGS
from graphrag.extract import PROMPT_VERSION, cache_path, extract

PRICE_IN, PRICE_CACHED, PRICE_OUT = 0.40, 0.10, 1.60   # gpt-4.1-mini list prices, USD / 1M tokens


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("tickers", nargs="*")
    ap.add_argument("--workers", type=int, default=12)
    args = ap.parse_args()

    names = {json.loads(line)["ticker"]: json.loads(line)["company"]
             for line in (PROJECT_ROOT / "data" / "manifest.jsonl").open()}
    chunks = [json.loads(line) for line in (PROJECT_ROOT / "data" / "chunks.jsonl").open()]
    if args.tickers:
        chunks = [c for c in chunks if c["ticker"] in {t.upper() for t in args.tickers}]
    todo = [c for c in chunks if not cache_path(c["id"]).exists()]
    print(f"{len(chunks):,} chunks, {len(chunks) - len(todo):,} cached, {len(todo):,} to extract "
          f"with {SETTINGS.llm_model}, prompt {PROMPT_VERSION}", flush=True)

    client = OpenAI(max_retries=0)
    t0, done, failed = time.perf_counter(), 0, 0
    with ThreadPoolExecutor(args.workers) as pool:
        futures = {pool.submit(extract, c, f"Filer: {names[c['ticker']]} ({c['ticker']}) · {c['form']} · "
                                          f"{c['section']}", client): c for c in todo}
        for f in as_completed(futures):
            try:
                f.result()
                done += 1
            except Exception as exc:  # noqa: BLE001 - one bad chunk is reported, the run goes on
                failed += 1
                print(f"  failed {futures[f]['id']}: {type(exc).__name__}: {str(exc)[:150]}", flush=True)
            if (done + failed) % 200 == 0:
                rate = (done + failed) / (time.perf_counter() - t0)
                print(f"  {done + failed:,}/{len(todo):,}  {rate:.1f}/s", flush=True)

    recs = [json.loads(cache_path(c["id"]).read_text()) for c in chunks if cache_path(c["id"]).exists()]
    tin = sum(r["input_tokens"] for r in recs)
    tcached = sum(r["cached_input_tokens"] for r in recs)
    tout = sum(r["output_tokens"] for r in recs)
    cost = ((tin - tcached) * PRICE_IN + tcached * PRICE_CACHED + tout * PRICE_OUT) / 1e6
    nrel = sum(len(r["relations"]) for r in recs)
    print(f"\n{len(recs):,} chunks extracted ({failed} failed this run), {nrel:,} relations, "
          f"{sum(1 for r in recs if r['relations']):,} chunks with any")
    print(f"tokens: {tin:,} in ({tcached:,} cached), {tout:,} out; est. cost ${cost:.2f} "
          f"(${cost / max(len(recs), 1) * 1000:.2f} per 1,000 chunks); {time.perf_counter() - t0:.0f}s this run")
    return 0


if __name__ == "__main__":
    sys.exit(main())
