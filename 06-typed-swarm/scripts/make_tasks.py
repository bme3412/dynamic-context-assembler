"""Phase 1: the 30 brief tasks, their answer keys, and a gold CaseFile for each.

The answer key is computed directly from the label files with set operations. The gold case file is built the way
the swarm must build one: a claim for every labelled fact the brief needs, each tied to the passage holding its
sentence; one SQL query per finding over those claims; findings from the query results. The exit check (also in
tests) is that every gold case file validates and scores 1.0 against its key: two routes to the same answer.

Templates:
- dependence: the suppliers X names, and the other dataset companies that buy from X's foundries;
- shared_suppliers: the suppliers both X and Y buy from;
- rival_geography: which of the competitors X names have subsidiaries in China and in Taiwan, and how many each.

Split: within each template, tasks in a fixed order, and every third one held out (positions 3, 6, 9, ...).

    uv run python scripts/make_tasks.py     # -> tasks/tasks.jsonl, tasks/keys.jsonl, tasks/gold/<id>.json
"""

from __future__ import annotations

import csv
import itertools
import json
import tempfile
from collections import defaultdict
from pathlib import Path

from swarm import db
from swarm.config import GOLD, ROOT
from swarm.labels import name_in, quote_in
from swarm.score import score
from swarm.search import load_passages
from swarm.state import VOCAB, CaseFile, Claim, Computation, Constraint, Delta, Finding, Task

OUT = ROOT / "tasks"
NAME = {"ADI": "Analog Devices", "AMAT": "Applied Materials", "AMD": "AMD", "AMKR": "Amkor", "AVGO": "Broadcom",
        "CDNS": "Cadence", "COHR": "Coherent", "ENTG": "Entegris", "INTC": "Intel", "KLAC": "KLA",
        "LRCX": "Lam Research", "LSCC": "Lattice", "MCHP": "Microchip", "MPWR": "Monolithic Power",
        "MRVL": "Marvell", "MTSI": "MACOM", "MU": "Micron", "NVDA": "NVIDIA", "NXPI": "NXP", "ON": "onsemi",
        "QCOM": "Qualcomm", "SNPS": "Synopsys", "SWKS": "Skyworks", "TER": "Teradyne", "TXN": "Texas Instruments",
        "WOLF": "Wolfspeed"}
GEO = ["China", "Taiwan"]
DATASET = set(VOCAB["tickers"])


def kind_id(kind: str) -> str | None:
    return None if kind == "customer" else kind.replace(" and ", "_").replace(" ", "_")


def load_labels():
    supply = list(csv.DictReader((GOLD / "supply.csv").open()))
    comps = list(csv.DictReader((GOLD / "competitors.csv").open()))
    subs = [r for r in csv.DictReader((GOLD / "subsidiaries.csv").open()) if r["jurisdiction"] in GEO]
    return supply, comps, subs


class Passages:
    def __init__(self):
        self.tenk, self.ex21 = defaultdict(list), defaultdict(list)
        for p in load_passages():
            (self.tenk if p["form"] == "10-K" else self.ex21)[p["ticker"]].append(p)

    def for_quote(self, filer: str, quote: str) -> dict:
        return next(p for p in self.tenk[filer] if quote_in(p["text"], quote))

    def for_subsidiary(self, parent: str, name: str) -> tuple[dict, str]:
        p = next(p for p in self.ex21[parent] if name_in(p["text"], name))
        line = next(ln for ln in p["text"].split("\n") if name_in(ln, name))
        return p, line


def tasks_and_keys(supply, comps, subs):
    sup = defaultdict(set)                    # customer -> suppliers
    for r in supply:
        sup[r["customer"]].add(r["supplier"])
    foundries = defaultdict(set)
    for r in supply:
        if kind_id(r["kind"]) == "foundry":
            foundries[r["customer"]].add(r["supplier"])
    buyers = defaultdict(set)                 # supplier -> customers
    for r in supply:
        buyers[r["supplier"]].add(r["customer"])
    rivals = defaultdict(set)
    for r in comps:
        rivals[r["company"]].add(r["competitor"])
    nsubs = defaultdict(int)
    for r in subs:
        nsubs[(r["parent_ticker"], r["jurisdiction"])] += 1
    namers = sorted({r["customer"] for r in supply if r["filer"] == r["customer"]})

    out = {"dependence": [], "shared_suppliers": [], "rival_geography": []}
    for x in namers:
        key = [{"measure": "suppliers", "subject": None, "jurisdiction": None, "companies": sorted(sup[x])}]
        if foundries[x]:
            peers = {c for f in foundries[x] for c in buyers[f]} & DATASET - {x}
            key.append({"measure": "foundry_peers", "subject": None, "jurisdiction": None, "companies": sorted(peers)})
        q = (f"Which suppliers does {NAME[x]} depend on, according to the filings, and which other companies in "
             f"the dataset buy from {NAME[x]}'s foundries?")
        cons = [Constraint(kind="only_dataset", values=[]), Constraint(kind="exclude_joint_ventures", values=[])]
        out["dependence"].append(([x], q, cons, key))
    pairs = sorted(((a, b) for a, b in itertools.combinations(namers, 2) if sup[a] & sup[b]),
                   key=lambda p: (-len(sup[p[0]] & sup[p[1]]), p))[:13]
    for a, b in sorted(pairs):
        q = f"Which suppliers do {NAME[a]} and {NAME[b]} both buy from, according to the filings?"
        key = [{"measure": "shared_suppliers", "subject": None, "jurisdiction": None,
                "companies": sorted(sup[a] & sup[b])}]
        out["shared_suppliers"].append(([a, b], q, [Constraint(kind="exclude_joint_ventures", values=[])], key))
    for x in sorted(rivals):
        key = []
        for j in GEO:
            have = sorted(c for c in rivals[x] if nsubs[(c, j)])
            key.append({"measure": "rivals_with_subsidiaries", "subject": None, "jurisdiction": j, "companies": have})
            key += [{"measure": "subsidiary_count", "subject": c, "jurisdiction": j, "count": nsubs[(c, j)]}
                    for c in have]
        q = (f"Which of the companies {NAME[x]} names as competitors in its 10-K have subsidiaries in China or "
             f"Taiwan, and how many in each?")
        out["rival_geography"].append(([x], q, [Constraint(kind="jurisdictions", values=GEO)], key))
    return out


def gold_case(task: Task, supply, comps, subs, ps: Passages) -> CaseFile:
    xs = task.companies
    claims: list[Claim] = []

    def add_supply(r):
        p = ps.for_quote(r["filer"], r["quote"])
        claims.append(Claim(id=f"c{len(claims) + 1}", relation="supplier_of", subject=r["supplier"],
                            object=r["customer"], kind=kind_id(r["kind"]), subsidiary=None, passage_id=p["id"],
                            quote=r["quote"], supersedes=None))

    if task.brief in ("dependence", "shared_suppliers"):
        rows = [r for r in supply if r["customer"] in xs]
        if task.brief == "dependence":
            fs = {r["supplier"] for r in rows if kind_id(r["kind"]) == "foundry"}
            rows += [r for r in supply if r["supplier"] in fs and r["customer"] in DATASET and r not in rows]
        for r in rows:
            add_supply(r)
    else:
        x = xs[0]
        rivals = [r for r in comps if r["company"] == x]
        for r in rivals:
            p = ps.for_quote(x, r["quote"])
            claims.append(Claim(id=f"c{len(claims) + 1}", relation="competes_with", subject=x,
                                object=r["competitor"], kind=None, subsidiary=None, passage_id=p["id"],
                                quote=r["quote"], supersedes=None))
        names = {r["competitor"] for r in rivals}
        for r in subs:
            if r["parent_ticker"] in names:
                p, line = ps.for_subsidiary(r["parent_ticker"], r["subsidiary"])
                claims.append(Claim(id=f"c{len(claims) + 1}", relation="subsidiary_in", subject=r["parent_ticker"],
                                    object=r["jurisdiction"], kind=None, subsidiary=r["subsidiary"],
                                    passage_id=p["id"], quote=line, supersedes=None))
    case = CaseFile(task=task).merge(Delta(agent="researcher", round=1, claims=claims))

    with tempfile.TemporaryDirectory() as tmp:
        path = db.build(case, Path(tmp) / "case.sqlite")
        comps_out, findings = [], []

        def compute(purpose: str, sql: str) -> tuple[str, list[dict]]:
            rows = db.query(path, sql)
            cid = f"q{len(comps_out) + 1}"
            comps_out.append(Computation(id=cid, purpose=purpose, sql=sql, uses_claims=[c.id for c in case.claims],
                                         result=rows, supersedes=None))
            return cid, rows

        if task.brief == "dependence":
            x = xs[0]
            cid, rows = compute(f"suppliers of {x}", "SELECT DISTINCT subject AS company FROM claims "
                                f"WHERE relation = 'supplier_of' AND object = '{x}'")
            findings.append(Finding(measure="suppliers", subject=None, jurisdiction=None,
                                    statement=f"{x} buys from {len(rows)} named suppliers",
                                    companies=[r["company"] for r in rows], count=None, supported_by=[cid]))
            cid, rows = compute(f"other dataset companies buying from {x}'s foundries", (
                "SELECT DISTINCT b.object AS company FROM claims f JOIN claims b ON b.subject = f.subject "
                "AND b.relation = 'supplier_of' JOIN companies k ON k.id = b.object AND k.in_dataset = 1 "
                f"WHERE f.relation = 'supplier_of' AND f.object = '{x}' AND f.kind = 'foundry' "
                f"AND b.object <> '{x}'"))
            if any(c.kind == "foundry" and c.object == x for c in case.claims):
                findings.append(Finding(measure="foundry_peers", subject=None, jurisdiction=None,
                                        statement=f"{len(rows)} other dataset companies buy from {x}'s foundries",
                                        companies=[r["company"] for r in rows], count=None, supported_by=[cid]))
        elif task.brief == "shared_suppliers":
            a, b = xs
            cid, rows = compute(f"suppliers of both {a} and {b}", (
                "SELECT DISTINCT p.subject AS company FROM claims p JOIN claims q ON q.subject = p.subject "
                f"WHERE p.relation = 'supplier_of' AND q.relation = 'supplier_of' AND p.object = '{a}' "
                f"AND q.object = '{b}'"))
            findings.append(Finding(measure="shared_suppliers", subject=None, jurisdiction=None,
                                    statement=f"{a} and {b} share {len(rows)} suppliers",
                                    companies=[r["company"] for r in rows], count=None, supported_by=[cid]))
        else:
            x = xs[0]
            cid, rows = compute(f"subsidiaries of {x}'s named competitors in China and Taiwan", (
                "SELECT s.subject AS company, s.object AS jurisdiction, COUNT(*) AS n FROM claims s "
                "JOIN claims r ON r.object = s.subject AND r.relation = 'competes_with' "
                f"WHERE r.subject = '{x}' AND s.relation = 'subsidiary_in' AND s.object IN ('China', 'Taiwan') "
                "GROUP BY s.subject, s.object ORDER BY s.object, s.subject"))
            for j in GEO:
                have = [r for r in rows if r["jurisdiction"] == j]
                findings.append(Finding(measure="rivals_with_subsidiaries", subject=None, jurisdiction=j,
                                        statement=f"{len(have)} of {x}'s named competitors have subsidiaries in {j}",
                                        companies=[r["company"] for r in have], count=None, supported_by=[cid]))
                findings += [Finding(measure="subsidiary_count", subject=r["company"], jurisdiction=j,
                                     statement=f"{r['company']} lists {r['n']} subsidiaries in {j}", companies=[],
                                     count=r["n"], supported_by=[cid]) for r in have]
    case = case.merge(Delta(agent="coder", round=1, computations=comps_out))
    return case.merge(Delta(agent="reviewer", round=1, findings=findings))


def main() -> None:
    supply, comps, subs = load_labels()
    ps = Passages()
    (OUT / "gold").mkdir(parents=True, exist_ok=True)
    tasks, keys, n = [], [], 0
    for brief, items in tasks_and_keys(supply, comps, subs).items():
        for k, (cos, q, cons, key) in enumerate(items, 1):
            n += 1
            t = Task(id=f"t{n:02d}", split="heldout" if k % 3 == 0 else "dev", brief=brief, companies=cos,
                     question=q, constraints=cons)
            tasks.append(t)
            keys.append({"id": t.id, "key": key})
    bad = 0
    for t, k in zip(tasks, keys, strict=True):
        case = gold_case(t, supply, comps, subs, ps)
        s = score(case.findings, k["key"])["score"]
        bad += s != 1.0
        (OUT / "gold" / f"{t.id}.json").write_text(case.model_dump_json(indent=1) + "\n")
        print(f"{t.id} {t.split:7} {t.brief:16} {'+'.join(t.companies):10} claims {len(case.claims):3}  "
              f"key items {len(k['key']):2}  gold score {s:.2f}")
    (OUT / "tasks.jsonl").write_text("".join(t.model_dump_json() + "\n" for t in tasks))
    (OUT / "keys.jsonl").write_text("".join(json.dumps(k) + "\n" for k in keys))
    print(f"{len(tasks)} tasks ({sum(t.split == 'dev' for t in tasks)} dev, "
          f"{sum(t.split == 'heldout' for t in tasks)} held out); gold case files scoring 1.0: {len(tasks) - bad}")


if __name__ == "__main__":
    main()
