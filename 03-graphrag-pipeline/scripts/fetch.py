"""Phase 1: download the corpus from EDGAR into data/raw/ and write data/manifest.jsonl.

For each company in companies.txt: the latest 10-K (primary document and Exhibit 21), the latest
DEF 14A, and every Form 3 and 4 (raw XML) filed in the last N months. Everything is cached, so a
second run makes only the submissions requests.

    uv run python scripts/fetch.py                 # all companies
    uv run python scripts/fetch.py NVDA AMD        # a subset
    uv run python scripts/fetch.py --no-ownership  # skip Form 3/4
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date, timedelta

from graphrag.config import PROJECT_ROOT
from graphrag.edgar import EdgarClient, EdgarError, Filing

COMPANIES = PROJECT_ROOT / "companies.txt"
MANIFEST = PROJECT_ROOT / "data" / "manifest.jsonl"
OWNERSHIP_FORMS = {"3", "4", "3/A", "4/A"}


def read_companies() -> list[str]:
    out = []
    for line in COMPANIES.read_text().splitlines():
        t = line.split("#", 1)[0].strip().upper()
        if t:
            out.append(t)
    return out


def latest(filings: list[Filing], form: str) -> Filing | None:
    return next((f for f in filings if f.form == form), None)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("tickers", nargs="*")
    ap.add_argument("--months", type=int, default=24, help="how far back to fetch Form 3/4")
    ap.add_argument("--no-ownership", action="store_true")
    args = ap.parse_args()

    tickers = [t.upper() for t in args.tickers] or read_companies()
    since = date.today() - timedelta(days=round(args.months * 30.44))
    client = EdgarClient()
    known = client.tickers()

    rows: list[dict] = []
    summary: list[tuple] = []
    for ticker in tickers:
        if ticker not in known:
            print(f"{ticker}: not in EDGAR's tickers file, skipped", file=sys.stderr)
            continue
        cik, name = known[ticker]["cik"], known[ticker]["title"]
        filings = client.filings(cik, since=since)

        def record(f: Filing, document: str, kind: str, body: bytes,
                   ticker: str = ticker, cik: int = cik, name: str = name) -> None:
            rows.append({
                "ticker": ticker, "cik": cik, "company": name, "form": f.form, "accession": f.accession,
                "filed": f.filed.isoformat(), "report_date": f.report_date, "kind": kind,
                "document": document, "url": f.doc_url(document),
                "path": str(client.cache_path(f.doc_url(document)).relative_to(PROJECT_ROOT)),
                "bytes": len(body),
            })

        tenk, proxy = latest(filings, "10-K"), latest(filings, "DEF 14A")
        n_ex21 = 0
        if tenk:
            record(tenk, tenk.primary_document, "10-K", client.document(tenk, tenk.primary_document))
            for d in client.filing_documents(tenk):
                if d["type"].upper().startswith("EX-21") and d["document"]:
                    record(tenk, d["document"], "EX-21", client.document(tenk, d["document"]))
                    n_ex21 += 1
        if proxy:
            record(proxy, proxy.primary_document, "DEF 14A", client.document(proxy, proxy.primary_document))

        n_own = n_own_failed = 0
        if not args.no_ownership:
            for f in filings:
                if f.form in OWNERSHIP_FORMS and f.filed >= since:
                    try:
                        record(f, f.raw_primary_document, "ownership", client.document(f, f.raw_primary_document))
                        n_own += 1
                    except EdgarError as exc:
                        n_own_failed += 1
                        print(f"  {ticker} {f.form} {f.accession}: {exc}", file=sys.stderr)

        mb = sum(r["bytes"] for r in rows if r["ticker"] == ticker) / 1e6
        summary.append((ticker, name[:28], tenk.filed if tenk else None, proxy.filed if proxy else None,
                        n_ex21, n_own, n_own_failed, mb))
        print(f"{ticker:6} 10-K {tenk.filed if tenk else '—'}  DEF 14A {proxy.filed if proxy else '—'}  "
              f"EX-21 {n_ex21}  Form 3/4 {n_own}  {mb:.1f} MB  (requests so far {client.requests_made})",
              flush=True)

    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    with MANIFEST.open("w") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")

    print(f"\n{'ticker':6} {'company':28} {'10-K':10} {'DEF 14A':10} {'EX-21':>5} {'3/4':>5} {'fail':>4} {'MB':>6}")
    for t, n, k, p, e, o, of, mb in summary:
        print(f"{t:6} {n:28} {k or '—'!s:10} {p or '—'!s:10} {e:5} {o:5} {of:4} {mb:6.1f}")
    missing = [s[0] for s in summary if not s[2] or not s[3] or not s[4]]
    print(f"\n{len(rows)} documents, {sum(r['bytes'] for r in rows) / 1e6:.0f} MB, "
          f"{client.requests_made} requests this run. Manifest: {MANIFEST.relative_to(PROJECT_ROOT)}")
    if missing:
        print(f"Missing a 10-K, DEF 14A or Exhibit 21: {', '.join(missing)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
