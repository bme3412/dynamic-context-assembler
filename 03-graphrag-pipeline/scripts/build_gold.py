"""Phase 2: gold tables from the structured filings, and the interlock check.

Reads data/manifest.jsonl (from fetch.py) and writes:
  gold/companies.csv     the corpus: ticker, CIK, name, which 10-K and proxy were used
  gold/roles.csv         one row per (person, company): director / officer, title, first and last filing
  gold/subsidiaries.csv  one row per Exhibit 21 entry
and prints the board interlocks: people who are directors or officers at two or more companies in the set.

    uv run python scripts/build_gold.py
"""

from __future__ import annotations

import csv
import json
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from datetime import date, timedelta
from itertools import combinations

from graphrag.config import PROJECT_ROOT
from graphrag.gold import (
    display_name,
    normalize_jurisdiction,
    parse_exhibit21,
    parse_ownership_xml,
    title_roles,
)

MANIFEST = PROJECT_ROOT / "data" / "manifest.jsonl"
GOLD = PROJECT_ROOT / "gold"

# The answer key is "as of the documents": what a reader of the corpus could know.
# - director_at_proxy: filed as a director on or before the proxy statement's date, and within the year
#   before it or any time after. Directors file at least once a year (the annual equity grant), so
#   someone who stopped filing over a year before the proxy had left; someone whose first filing as a
#   director comes after the proxy joined later, and the proxy cannot name them.
# - officer_at_10k: the same rule for officers against the 10-K's date (the 10-K lists the executive
#   officers).
WINDOW_DAYS = 365


def main() -> int:
    rows = [json.loads(line) for line in MANIFEST.open()]
    companies: dict[str, dict] = {}
    for r in rows:
        c = companies.setdefault(r["ticker"], {"ticker": r["ticker"], "cik": str(r["cik"]), "name": r["company"]})
        if r["kind"] in ("10-K", "DEF 14A"):
            key = "10k" if r["kind"] == "10-K" else "proxy"
            c[f"{key}_accession"], c[f"{key}_filed"] = r["accession"], r["filed"]
    by_cik = {c["cik"]: c for c in companies.values()}

    # --- roles from Form 3/4 -------------------------------------------------------------------
    agg: dict[tuple[str, str], dict] = {}
    n_files = n_bad = 0
    for r in rows:
        if r["kind"] != "ownership":
            continue
        n_files += 1
        try:
            filings = parse_ownership_xml((PROJECT_ROOT / r["path"]).read_bytes(), r["accession"], r["form"])
        except ET.ParseError as exc:  # malformed XML: count it and move on
            n_bad += 1
            print(f"  unreadable {r['path']}: {exc}", file=sys.stderr)
            continue
        for f in filings:
            if f.issuer_cik != str(r["cik"]):  # the company filing as an owner of someone else
                continue
            a = agg.setdefault((f.owner_cik, f.issuer_cik), {
                "owner_cik": f.owner_cik, "owner_name": display_name(f.owner_name_raw),
                "owner_name_raw": f.owner_name_raw, "issuer_cik": f.issuer_cik,
                "issuer_ticker": by_cik[f.issuer_cik]["ticker"], "is_director": False, "is_officer": False,
                "officer_title": "", "first_seen": r["filed"], "last_seen": r["filed"],
                "first_director_filing": "", "last_director_filing": "", "first_officer_filing": "",
                "last_officer_filing": "", "last_title_filing": "", "n_filings": 0})
            a["n_filings"] += 1
            a["first_seen"], a["last_seen"] = min(a["first_seen"], r["filed"]), max(a["last_seen"], r["filed"])
            if f.is_director:
                a["is_director"] = True
                a["first_director_filing"] = min(a["first_director_filing"] or r["filed"], r["filed"])
                a["last_director_filing"] = max(a["last_director_filing"], r["filed"])
            if f.is_officer:
                a["is_officer"] = True
                a["first_officer_filing"] = min(a["first_officer_filing"] or r["filed"], r["filed"])
                a["last_officer_filing"] = max(a["last_officer_filing"], r["filed"])
                if f.officer_title and r["filed"] >= a["last_title_filing"]:
                    a["officer_title"], a["last_title_filing"] = f.officer_title, r["filed"]

    roles = sorted(agg.values(), key=lambda a: (a["issuer_ticker"], not a["is_director"], a["owner_name"]))
    for a in roles:
        c = by_cik[a["issuer_cik"]]
        a["director_at_proxy"] = _held_at(a["is_director"], a["first_director_filing"], a["last_director_filing"],
                                          c.get("proxy_filed"))
        a["officer_at_10k"] = _held_at(a["is_officer"], a["first_officer_filing"], a["last_officer_filing"],
                                       c.get("10k_filed"))
        a["title_roles"] = "|".join(sorted(title_roles(a["officer_title"])))

    # Hand-checked corrections where Form 3/4 timing misreads board membership: directors who left before
    # the proxy, nominees whose first Form 3/4 came after it, CEOs whose filings omit the director flag.
    # Each one quotes the proxy (gold/role_overrides.csv).
    n_over = 0
    for o in csv.DictReader((GOLD / "role_overrides.csv").open()):
        a = agg.get((o["owner_cik"], next(c["cik"] for c in companies.values() if c["ticker"] == o["ticker"])))
        if a is None:
            raise SystemExit(f"override for unknown role: {o}")
        a["director_at_proxy"] = o["director_at_proxy"] == "True"
        a["is_director"] = a["is_director"] or a["director_at_proxy"]
        a["override"] = o["quote"]
        n_over += 1
    for a in roles:
        a.setdefault("override", "")

    # --- subsidiaries from Exhibit 21 ----------------------------------------------------------
    subs = []
    for r in rows:
        if r["kind"] != "EX-21":
            continue
        doc = (PROJECT_ROOT / r["path"]).read_text(errors="replace")
        for name, jur in parse_exhibit21(doc, registrant=r["company"]):
            subs.append({"parent_cik": str(r["cik"]), "parent_ticker": r["ticker"], "subsidiary": name,
                         "jurisdiction": normalize_jurisdiction(jur), "jurisdiction_raw": jur,
                         "accession": r["accession"]})

    # --- write ---------------------------------------------------------------------------------
    GOLD.mkdir(exist_ok=True)
    _write(GOLD / "companies.csv", sorted(companies.values(), key=lambda c: c["ticker"]))
    _write(GOLD / "roles.csv", [{k: v for k, v in a.items() if k != "last_title_filing"} for a in roles])
    _write(GOLD / "subsidiaries.csv", subs)

    # --- report --------------------------------------------------------------------------------
    print(f"{len(companies)} companies, {n_files} Form 3/4 files ({n_bad} unreadable), {n_over} hand-checked overrides")
    print(f"roles.csv: {len(roles)} person-company rows, {len({a['owner_cik'] for a in roles})} people, "
          f"{sum(a['director_at_proxy'] for a in roles)} director seats as of the proxies, "
          f"{sum(a['officer_at_10k'] for a in roles)} officer roles as of the 10-Ks")
    print(f"subsidiaries.csv: {len(subs)} rows, "
          f"{sum(1 for s in subs if not s['jurisdiction'])} without a jurisdiction")

    print(f"\n{'ticker':6} {'directors':>9} {'@proxy':>7} {'officers':>8} {'@10-K':>6}  CEO / CFO as of the 10-K")
    for t in sorted(companies):
        rs = [a for a in roles if a["issuer_ticker"] == t]
        ceo = [a["owner_name"] for a in rs if a["officer_at_10k"] and "CEO" in a["title_roles"].split("|")]
        cfo = [a["owner_name"] for a in rs if a["officer_at_10k"] and "CFO" in a["title_roles"].split("|")]
        print(f"{t:6} {sum(a['is_director'] for a in rs):9} {sum(a['director_at_proxy'] for a in rs):7} "
              f"{sum(a['is_officer'] for a in rs):8} {sum(a['officer_at_10k'] for a in rs):6}  "
              f"{', '.join(ceo) or '—'} / {', '.join(cfo) or '—'}")

    # Interlocks the corpus can support: both roles held as of the documents that would state them.
    people = defaultdict(list)
    for a in roles:
        if a["director_at_proxy"] or a["officer_at_10k"]:
            people[a["owner_cik"]].append(a)
    shared = {cik: rs for cik, rs in people.items() if len(rs) > 1}
    pairs = defaultdict(set)
    for rs in shared.values():
        for x, y in combinations(sorted(a["issuer_ticker"] for a in rs), 2):
            pairs[(x, y)].add(rs[0]["owner_name"])
    print(f"\nInterlocks as of the documents: {len(shared)} people hold roles at two or more companies in the set, "
          f"linking {len(pairs)} company pairs")
    for cik, rs in sorted(shared.items(), key=lambda kv: kv[1][0]["owner_name"]):
        held = ", ".join(f"{a['issuer_ticker']} ({'director' if a['director_at_proxy'] else ''}"
                         f"{'/' if a['director_at_proxy'] and a['officer_at_10k'] else ''}"
                         f"{a['officer_title'] if a['officer_at_10k'] else ''})" for a in rs)
        print(f"  {rs[0]['owner_name']:28} {held}")
    return 0


def _held_at(held: bool, first: str, last: str, doc_date: str | None) -> bool:
    if not (held and doc_date):
        return False
    cutoff = (date.fromisoformat(doc_date) - timedelta(days=WINDOW_DAYS)).isoformat()
    return first <= doc_date and last >= cutoff


def _write(path, rows: list[dict]) -> None:
    with path.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    sys.exit(main())
