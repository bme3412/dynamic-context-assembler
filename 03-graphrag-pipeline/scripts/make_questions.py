"""Phase 2: generate the templated eval questions from the gold tables.

Every answer is a set of entities: people (by owner CIK), companies (by CIK) or subsidiaries (by
name), graded by set F1. Templates are filled from gold/ with a fixed seed, so the file is
reproducible. Questions whose answer would be empty or longer than MAX_ANSWERS are skipped: an empty
set can't be scored by F1, and a long list mostly tests recall of one document.

    uv run python scripts/make_questions.py     # -> eval/questions.jsonl
"""

from __future__ import annotations

import csv
import json
import random
import sys
from collections import Counter, defaultdict

from graphrag.config import PROJECT_ROOT

GOLD = PROJECT_ROOT / "gold"
OUT = PROJECT_ROOT / "eval" / "questions.jsonl"
SEED = 3
MAX_ANSWERS = 6


def load(name: str) -> list[dict]:
    with (GOLD / name).open() as fh:
        return list(csv.DictReader(fh))


def main() -> int:
    rng = random.Random(SEED)
    companies = {c["ticker"]: c for c in load("companies.csv")}
    roles = load("roles.csv")
    subs = load("subsidiaries.csv")
    for r in roles:
        r["director_at_proxy"] = r["director_at_proxy"] == "True"
        r["officer_at_10k"] = r["officer_at_10k"] == "True"

    def cname(t: str) -> str:
        return _pretty_company(companies[t]["name"])

    def person(r: dict) -> dict:
        return {"id": f"person:{r['owner_cik']}", "name": r["owner_name"]}

    def company(t: str) -> dict:
        return {"id": f"company:{companies[t]['cik']}", "name": cname(t), "ticker": t}

    board = defaultdict(list)         # ticker -> director rows
    officers = defaultdict(list)      # ticker -> officer rows
    held = defaultdict(dict)          # owner cik -> ticker -> row
    for r in roles:
        if r["director_at_proxy"]:
            board[r["issuer_ticker"]].append(r)
        if r["officer_at_10k"]:
            officers[r["issuer_ticker"]].append(r)
        if r["director_at_proxy"] or r["officer_at_10k"]:
            held[r["owner_cik"]][r["issuer_ticker"]] = r
    subs_in = defaultdict(lambda: defaultdict(list))  # ticker -> jurisdiction -> names
    for s in subs:
        if s["jurisdiction"]:
            subs_in[s["parent_ticker"]][s["jurisdiction"]].append(s["subsidiary"])

    def shares_director(t: str) -> set[str]:
        out = set()
        for r in board[t]:
            out |= {u for u, h in held[r["owner_cik"]].items() if u != t and h["director_at_proxy"]}
        return out

    qs: list[dict] = []

    def add(qtype: str, hops: int, text: str, answer: list[dict], kind: str, path: str) -> None:
        qs.append({"id": f"q{len(qs) + 1:03d}", "type": qtype, "hops": hops, "question": text,
                   "answer_kind": kind, "answer": sorted(answer, key=lambda a: a["name"]), "gold_path": path})

    tickers = sorted(companies)

    # 1-hop: board membership (10)
    for t in rng.sample(tickers, 10):
        add("board", 1, f"Who serves on the board of directors of {cname(t)}?",
            [person(r) for r in board[t]], "person", f"(:Person)-[:DIRECTOR_OF]->({t}) as of its proxy")

    # 1-hop: CEO / CFO (5), only where exactly one person held the title as of the 10-K
    single = [(t, role) for t in tickers for role in ("CEO", "CFO")
              if sum(role in r["title_roles"].split("|") for r in officers[t]) == 1]
    for t, role in rng.sample(single, 5):
        [r] = [r for r in officers[t] if role in r["title_roles"].split("|")]
        title = "chief executive officer" if role == "CEO" else "chief financial officer"
        add("officer", 1, f"Who is the {title} of {cname(t)}?", [person(r)], "person",
            f"(:Person)-[:OFFICER_OF {{title ~ {role}}}]->({t}) as of its 10-K")

    # 2-hop: companies sharing a director (up to 10)
    linked = [t for t in tickers if shares_director(t)]
    for t in rng.sample(linked, min(10, len(linked))):
        add("shared_director", 2, f"Which other companies in the corpus share a board member with {cname(t)}?",
            [company(u) for u in sorted(shares_director(t))], "company",
            f"({t})<-[:DIRECTOR_OF]-(p)-[:DIRECTOR_OF]->(c)")

    # 2-hop: boards that include an executive officer of X (all that exist)
    for t in tickers:
        hits = sorted({u for r in officers[t] for u, h in held[r["owner_cik"]].items()
                       if u != t and h["director_at_proxy"]})
        if hits:
            add("officer_on_board", 2,
                f"Which other companies in the corpus have an executive officer of {cname(t)} on their board?",
                [company(u) for u in hits], "company", f"({t})<-[:OFFICER_OF]-(p)-[:DIRECTOR_OF]->(c)")

    # 2-hop: subsidiaries in a jurisdiction (10), skipping Delaware so the set isn't all one state
    options = [(t, j, names) for t in tickers for j, names in subs_in[t].items()
               if j != "Delaware" and 2 <= len(names) <= MAX_ANSWERS]
    for t, j, names in rng.sample(options, 10):
        add("subsidiary", 2, f"Which subsidiaries of {cname(t)} are incorporated or organized in {j}?",
            [{"id": f"subsidiary:{t}:{n}", "name": n} for n in sorted(set(names))], "subsidiary",
            f"(s)-[:SUBSIDIARY_OF]->({t}), s.jurisdiction = {j}")

    # 3-hop: directors of X who sit on the board of a company with a subsidiary in J (up to 10)
    three = []
    for t in tickers:
        for j in sorted({j for u in shares_director(t) for j in subs_in[u]} - {"Delaware"}):
            ans = [r for r in board[t] if any(
                u != t and h["director_at_proxy"] and j in subs_in[u] for u, h in held[r["owner_cik"]].items())]
            if 1 <= len(ans) <= MAX_ANSWERS:
                three.append((t, j, ans))
    # Spread over companies: at most two per company.
    rng.shuffle(three)
    per = Counter()
    for t, j, ans in three:
        if per[t] < 2 and sum(q["type"] == "director_elsewhere_subsidiary" for q in qs) < 10:
            per[t] += 1
            add("director_elsewhere_subsidiary", 3,
                f"Which directors of {cname(t)} also sit on the board of another company in the corpus "
                f"that has a subsidiary in {j}?",
                [person(r) for r in ans], "person",
                f"({t})<-[:DIRECTOR_OF]-(p)-[:DIRECTOR_OF]->(c)<-[:SUBSIDIARY_OF]-(s {{jurisdiction: {j}}})")

    # 3-hop via hand-labelled competitor edges (gold/competitors.csv, quoted from each 10-K).
    competitors = defaultdict(set)
    for row in load("competitors.csv"):
        competitors[row["company"]].add(row["competitor"])

    def outside_directors(c: str, exclude: str) -> list[dict]:
        """Board members of c who also sit on another corpus board (not exclude's)."""
        return [r for r in board[c] if any(u not in (c, exclude) and h["director_at_proxy"]
                                           for u, h in held[r["owner_cik"]].items())]

    people_q, company_q = [], []
    for x in sorted(competitors):
        rows = {r["owner_cik"]: r for c in competitors[x] for r in outside_directors(c, x)}
        if 1 <= len(rows) <= MAX_ANSWERS:
            people_q.append((x, list(rows.values())))
        linked_cos = {u for c in competitors[x] for r in board[c] for u, h in held[r["owner_cik"]].items()
                      if u not in (c, x) and h["director_at_proxy"]} - competitors[x]
        if 1 <= len(linked_cos) <= MAX_ANSWERS:
            company_q.append((x, sorted(linked_cos)))
    for x, rows in rng.sample(people_q, min(6, len(people_q))):
        add("competitor_director_elsewhere", 3,
            f"Which board members of the companies that {cname(x)} names as competitors in its 10-K also sit on "
            f"the board of another company in the corpus?",
            [person(r) for r in rows], "person",
            f"({x})-[:COMPETES_WITH]->(c)<-[:DIRECTOR_OF]-(p)-[:DIRECTOR_OF]->(d)")
    for x, cos in rng.sample(company_q, min(4, len(company_q))):
        add("competitor_shared_director", 3,
            f"Which other companies in the corpus share a board member with a company that {cname(x)} names as a "
            f"competitor in its 10-K?",
            [company(u) for u in cos], "company",
            f"({x})-[:COMPETES_WITH]->(c)<-[:DIRECTOR_OF]-(p)-[:DIRECTOR_OF]->(d), d not a named competitor")

    # Not graph questions: one company's choice, stated in one sentence, with no relation in the schema.
    # Hand-checked in eval/handwritten.jsonl with the quote; retrieval should do better than the graph here.
    templates = {
        "consultant": "Which firm does {co}'s compensation committee use as its independent compensation consultant?",
        "solicitor": "Which firm did {co} hire to help solicit proxies for its annual meeting?",
    }
    with (PROJECT_ROOT / "eval" / "handwritten.jsonl").open() as fh:
        for h in map(json.loads, fh):
            add(f"lookup_{h['kind']}", 1, templates[h["kind"]].format(co=cname(h["ticker"])),
                [{"id": f"org:{h['answer']}", "name": h["answer"]}], "organization",
                f"one sentence in {h['ticker']}'s proxy ({h['accession']}): \"{h['quote']}\"")

    OUT.parent.mkdir(exist_ok=True)
    with OUT.open("w") as fh:
        for q in qs:
            fh.write(json.dumps(q) + "\n")
    by = Counter((q["type"], q["hops"]) for q in qs)
    for (qtype, hops), n in sorted(by.items(), key=lambda kv: kv[0][1]):
        print(f"{hops}-hop  {qtype:30} {n}")
    print(f"{len(qs)} questions -> {OUT.relative_to(PROJECT_ROOT)}")
    return 0


def _pretty_company(name: str) -> str:
    """EDGAR's 'QUALCOMM INC/DE' -> 'Qualcomm Inc'; names already in mixed case are kept."""
    name = name.split("/")[0].strip().rstrip(",")
    if any(c.islower() for c in name):
        return name
    keep = {"NVIDIA", "AMD", "KLA", "ON", "NXP", "MACOM"}
    return " ".join(w if w in keep else w.capitalize() for w in name.split())


if __name__ == "__main__":
    sys.exit(main())
