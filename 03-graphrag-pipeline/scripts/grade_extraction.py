"""Phase 5: grade extracted relations against the answer key, per relation type.

    uv run python scripts/grade_extraction.py LRCX KLAC     # filers to grade (default: all extracted)
    uv run python scripts/grade_extraction.py --show 15     # print up to 15 errors per type

Names are matched with the same rules as QA grading (graphrag.evaluate). This grades extraction alone:
no entity resolution yet, so a person extracted twice under two spellings counts once if both match.

- DIRECTOR_OF / OFFICER_OF: recall over the filers' own boards and officers (gold); precision over every
  extracted pair whose company is in the corpus (a person matching a gold role that isn't current, or no
  gold role at all, is a false positive).
- SUBSIDIARY_OF: recall over the filers' Exhibit 21; precision over extracted subsidiaries of the filer.
  Jurisdiction accuracy is reported for the matched ones.
- COMPETES_WITH: against gold/competitors.csv, for filers that have labels; corpus companies only.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict

from graphrag.config import PROJECT_ROOT
from graphrag.evaluate import company_matches, name_matches, person_matches
from graphrag.extract import cache_path, evidence_found, grounded, usable
from graphrag.gold import normalize_jurisdiction

GOLD = PROJECT_ROOT / "gold"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("tickers", nargs="*")
    ap.add_argument("--show", type=int, default=0)
    ap.add_argument("--ungrounded", action="store_true", help="keep relations not supported by the chunk text")
    args = ap.parse_args()

    companies = list(csv.DictReader((GOLD / "companies.csv").open()))
    roles = list(csv.DictReader((GOLD / "roles.csv").open()))
    subs = list(csv.DictReader((GOLD / "subsidiaries.csv").open()))
    comps = list(csv.DictReader((GOLD / "competitors.csv").open()))
    chunks = {c["id"]: c for c in map(json.loads, (PROJECT_ROOT / "data" / "chunks.jsonl").open())}
    recs = [json.loads(cache_path(cid).read_text()) for cid in chunks if cache_path(cid).exists()]
    filers = {t.upper() for t in args.tickers} or {r["ticker"] for r in recs}
    recs = [r for r in recs if r["ticker"] in filers]

    def corpus_ticker(name: str) -> str | None:
        return next((c["ticker"] for c in companies if company_matches(name, c["name"], c["ticker"])), None)

    rels = [(r, rel) for r in recs for rel in r["relations"] if usable(rel, r["form"])
            and (args.ungrounded or grounded(rel, chunks[r["chunk_id"]]["text"]))]
    ev_ok = sum(evidence_found(rel, chunks[r["chunk_id"]]["text"]) for r, rel in rels)
    print(f"{len(recs):,} chunks from {len(filers)} filers, {len(rels):,} relations; "
          f"evidence found verbatim in the chunk for {ev_ok / max(len(rels), 1):.0%}")
    by_rel = defaultdict(list)
    for r, rel in rels:
        by_rel[rel["relation"]].append((r, rel))
    print("by type: " + ", ".join(f"{k} {len(v)}" for k, v in sorted(by_rel.items())))

    rows = []
    surname_only = defaultdict(int)
    for rel_type, flag in (("DIRECTOR_OF", "director_at_proxy"), ("OFFICER_OF", "officer_at_10k")):
        found, fps = set(), []
        for r, rel in by_rel[rel_type]:
            t = corpus_ticker(rel["tail"])
            if not t:
                continue  # a company outside the corpus: no gold to grade against
            cand = [g for g in roles if g["issuer_ticker"] == t and person_matches(rel["head"], g["owner_name_raw"])]
            if not cand:  # 'Mr. Talwalkar': accept a surname that is unique among this company's people
                cand = [g for g in roles if g["issuer_ticker"] == t
                        and person_matches(rel["head"], g["owner_name_raw"], allow_surname_only=True)]
                if len(cand) == 1:
                    surname_only[rel_type] += 1
                else:
                    cand = []
            cur = [g for g in cand if g[flag] == "True"]
            if cur:
                found.add((cur[0]["owner_cik"], t))
            else:
                fps.append(f"{rel['head']} -> {t}" + (" (gold: not current)" if cand else " (no gold role)")
                           + f"  «{rel['evidence'][:90]}»")
        gold = {(g["owner_cik"], g["issuer_ticker"]) for g in roles if g["issuer_ticker"] in filers and g[flag] == "True"}
        tp_r = len(found & gold)
        n_pred_pairs = len(found) + len(set(fps))
        missed = [next(g["owner_name"] + " -> " + g["issuer_ticker"] for g in roles
                       if (g["owner_cik"], g["issuer_ticker"]) == k) for k in gold - found]
        rows.append((rel_type, len(found) / max(n_pred_pairs, 1), tp_r / max(len(gold), 1), len(gold),
                     sorted(set(fps)), sorted(missed)))

    # Subsidiaries
    gold_subs = [s for s in subs if s["parent_ticker"] in filers]
    found_idx, fps, jur_ok, jur_n = set(), [], 0, 0
    for r, rel in by_rel["SUBSIDIARY_OF"]:
        if corpus_ticker(rel["tail"]) != r["ticker"]:
            continue
        hits = [i for i, s in enumerate(gold_subs) if s["parent_ticker"] == r["ticker"] and name_matches(rel["head"], s["subsidiary"])]
        if hits:
            found_idx.add(hits[0])
            if gold_subs[hits[0]]["jurisdiction"]:
                jur_n += 1
                jur_ok += normalize_jurisdiction(rel.get("jurisdiction") or "") == gold_subs[hits[0]]["jurisdiction"]
        else:
            fps.append(f"{rel['head']} ({rel.get('jurisdiction')}) -> {r['ticker']}")
    preds = len(found_idx) + len(set(fps))
    rows.append(("SUBSIDIARY_OF", len(found_idx) / max(preds, 1), len(found_idx) / max(len(gold_subs), 1),
                 len(gold_subs), sorted(set(fps)),
                 sorted(gold_subs[i]["subsidiary"] for i in set(range(len(gold_subs))) - found_idx)))

    # Competitors
    labelled = {c["company"] for c in comps}
    gold_c = {(c["company"], c["competitor"]) for c in comps if c["company"] in filers}
    found_c, fps = set(), []
    for r, rel in by_rel["COMPETES_WITH"]:
        if r["ticker"] not in labelled:
            continue
        h, t = corpus_ticker(rel["head"]), corpus_ticker(rel["tail"])
        if not t or t == r["ticker"]:
            continue
        pair = (h or r["ticker"], t)
        (found_c.add(pair) if pair in gold_c else fps.append(f"{pair[0]} -> {pair[1]}  «{rel['evidence'][:90]}»"))
    if gold_c:
        rows.append(("COMPETES_WITH", len(found_c) / max(len(found_c) + len(set(fps)), 1),
                     len(found_c) / len(gold_c), len(gold_c), sorted(set(fps)),
                     sorted(f"{a} -> {b}" for a, b in gold_c - found_c)))

    print(f"\n{'relation':14} {'precision':>9} {'recall':>7} {'gold':>5}")
    for name, p, rc, n, _, _ in rows:
        print(f"{name:14} {p:9.2f} {rc:7.2f} {n:5}")
    for k, v in surname_only.items():
        print(f"{k}: {v} extracted names matched on surname alone (left for entity resolution)")
    if jur_n:
        print(f"subsidiary jurisdiction correct for {jur_ok / jur_n:.0%} of {jur_n} matched")
    if args.show:
        for name, _, _, _, fps, missed in rows:
            print(f"\n## {name}: false positives ({len(fps)})")
            for x in fps[:args.show]:
                print("   ", x)
            print(f"## {name}: missed ({len(missed)})")
            for x in missed[:args.show]:
                print("   ", x)
    return 0


if __name__ == "__main__":
    sys.exit(main())
