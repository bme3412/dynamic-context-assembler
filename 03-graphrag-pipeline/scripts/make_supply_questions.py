"""Supply-chain and geography questions, with answers from the hand-labelled tables only.

The answer key is never the graph: supply links come from gold/supply.csv (one row per link a 10-K states,
with its quote), subsidiaries from Exhibit 21 (gold/subsidiaries.csv) and competitors from gold/competitors.csv.
Every answer is a set of companies, graded by set F1. Each answer entity carries aliases, so 'TSMC', 'TSM' and
'TAIWAN SEMICONDUCTOR MANUFACTURING CO LTD' all match Taiwan Semiconductor Manufacturing Company Limited.

    uv run python scripts/make_supply_questions.py   # -> eval/supply_questions.jsonl (dev) and
                                                     #    eval/supply_questions_heldout.jsonl (held out)
"""

from __future__ import annotations

import csv
import json
import sys
from collections import defaultdict

from graphrag.config import PROJECT_ROOT

GOLD = PROJECT_ROOT / "gold"

# Display name and aliases. Corpus companies are keyed by ticker, everything else by the short name in supply.csv.
ENTITIES = {
    "NVDA": ("NVIDIA Corp", ["NVIDIA"]), "AMD": ("Advanced Micro Devices, Inc.", ["AMD"]),
    "QCOM": ("Qualcomm Inc", ["Qualcomm", "QUALCOMM INC/DE"]), "AVGO": ("Broadcom Inc.", ["Broadcom"]),
    "INTC": ("Intel Corp", ["Intel"]), "ADI": ("Analog Devices Inc", ["Analog Devices", "ADI"]),
    "LSCC": ("Lattice Semiconductor Corp", ["Lattice"]), "TER": ("Teradyne, Inc", ["Teradyne"]),
    "MCHP": ("Microchip Technology Inc", ["Microchip"]), "MRVL": ("Marvell Technology, Inc.", ["Marvell"]),
    "MU": ("Micron Technology Inc", ["Micron"]), "AMKR": ("Amkor Technology, Inc.", ["Amkor"]),
    "COHR": ("Coherent Corp.", ["Coherent"]), "KLAC": ("KLA Corp", ["KLA"]), "ENTG": ("Entegris Inc", ["Entegris"]),
    "LRCX": ("Lam Research Corp", ["Lam Research", "Lam"]), "NXPI": ("NXP Semiconductors N.V.", ["NXP"]),
    "SWKS": ("Skyworks Solutions, Inc.", ["Skyworks"]), "MTSI": ("MACOM Technology Solutions Holdings, Inc.", ["MACOM"]),
    "MPWR": ("Monolithic Power Systems Inc", ["Monolithic Power"]), "TXN": ("Texas Instruments Inc", ["Texas Instruments", "TI"]),
    "ON": ("ON Semiconductor Corp", ["onsemi", "ON Semiconductor"]),
    "TSMC": ("Taiwan Semiconductor Manufacturing Company Limited", ["TSMC", "TSM"]),
    "Samsung Electronics": ("Samsung Electronics Co., Ltd.", ["Samsung", "Samsung Semiconductor"]),
    "GlobalFoundries": ("GLOBALFOUNDRIES Inc.", ["GF", "GFS"]),
    "UMC": ("United Microelectronics Corporation", ["UMC"]),
    "USJC": ("United Semiconductor Japan Corporation", ["USJC"]),
    "Seiko Epson": ("Seiko Epson Corporation", ["Epson"]),
    "SMIC": ("Semiconductor Manufacturing International Corporation", ["SMIC"]),
    "SK hynix": ("SK hynix Inc.", ["SK Hynix", "Hynix"]),
    "Hon Hai": ("Hon Hai Precision Industry Co., Ltd.", ["Foxconn", "Foxconn Technology Group", "Hon Hai"]),
    "Wistron": ("Wistron Corporation", []), "Fabrinet": ("Fabrinet", []),
    "ASE": ("Advanced Semiconductor Engineering, Inc.", ["ASE"]),
    "SPIL": ("Siliconware Precision Industries Co., Ltd.", ["SPIL", "Siliconware"]),
    "KYEC": ("King Yuan Electronics Company", ["KYEC", "King Yuan"]),
    "STATS ChipPAC": ("STATS ChipPAC", ["STATS"]), "Sanmina": ("Sanmina Corporation", ["Sanmina"]),
    "ASML": ("ASML Holding N.V.", ["ASML"]), "Flex": ("Flex Ltd.", []), "Plexus": ("Plexus Corp.", []),
    "SAM Meerkat": ("SAM Meerkat", []), "Apple": ("Apple Inc.", ["Apple"]), "Xiaomi": ("Xiaomi Corporation", ["Xiaomi"]),
    "Aptiv": ("Aptiv PLC", ["Aptiv"]),
    "Aumovio": ("Aumovio", []), "Bosch": ("Robert Bosch GmbH", ["Bosch"]), "Denso": ("Denso Corporation", ["Denso"]),
    "Harman Auto": ("Harman Auto", ["Harman"]), "Hyundai": ("Hyundai", []), "LGE Automotive": ("LGE Automotive", []),
    "Visteon": ("Visteon Corporation", ["Visteon"]), "Arrow": ("Arrow Electronics, Inc.", ["Arrow"]),
    "Avnet": ("Avnet, Inc.", ["Avnet"]), "Nexty": ("Nexty", []), "WT Micro": ("WT Microelectronics", ["WT Micro"]),
    "World Peace": ("World Peace Industrial", ["World Peace", "WPG"]),
}
SHORT = {k: (v[1][0] if v[1] else v[0]) for k, v in ENTITIES.items()}   # how a question names it


def load(name: str) -> list[dict]:
    with (GOLD / name).open() as fh:
        return list(csv.DictReader(fh))


def ent(k: str) -> dict:
    name, aliases = ENTITIES[k]
    return {"id": f"org:{k}", "name": name, "aliases": sorted(set(aliases) | ({k} if k.isupper() else set()))}


def register_corpus() -> set[str]:
    """Corpus companies no question names get their EDGAR name. Returns the corpus tickers."""
    rows = load("companies.csv")
    for c in rows:
        ENTITIES.setdefault(c["ticker"], (c["name"], []))
    return {c["ticker"] for c in rows}


# Each set is the same templates with different companies and countries. The held-out set was frozen on
# 2026-12-22, before the supply-kind extraction and the prompt changes it is meant to judge; it is run only to
# report, never to tune.
SETS = {
    "dev": dict(
        prefix="s", out="supply_questions.jsonl",
        suppliers_of=["NVDA", "AMD", "QCOM", "AVGO", "LSCC", "TER", "INTC"],
        customers_of_supplier=["TSMC", "Samsung Electronics", "AMKR", "ASE", "GlobalFoundries", "SPIL", "MU"],
        named_customers=["LRCX", "NXPI", "AMKR"],
        sells_to=["TSMC", "Samsung Electronics", "Apple"],
        competitor_uses_supplier=[("NVDA", "TSMC"), ("MRVL", "TSMC"), ("SWKS", "TSMC")],
        shared_supplier_competitors=["NVDA"],
        shared_supplier=[("NVDA", "QCOM")],
        sells_to_suppliers_foundry=["NVDA"],
        competitor_subsidiary=[("NVDA", "China"), ("SWKS", "China"), ("MTSI", "Taiwan")],
        supplier_customer_subsidiary=[("TSMC", "Taiwan")],
        subsidiary_both=[("China", "Taiwan")]),
    "heldout": dict(
        prefix="h", out="supply_questions_heldout.jsonl",
        suppliers_of=["ADI", "MCHP"],
        customers_of_supplier=["UMC", "Hon Hai", "SK hynix"],
        named_customers=["MCHP", "KLAC", "SWKS"],
        sells_to=["Arrow", "SK hynix", "MU"],
        competitor_uses_supplier=[("NVDA", "Samsung Electronics"), ("MTSI", "TSMC"), ("SWKS", "AMKR")],
        shared_supplier_competitors=[],
        shared_supplier=[("AMD", "QCOM"), ("LSCC", "AVGO")],
        sells_to_suppliers_foundry=["AMD"],
        competitor_subsidiary=[("MRVL", "China"), ("NVDA", "Taiwan"), ("MTSI", "China")],
        supplier_customer_subsidiary=[("AMKR", "China")],
        subsidiary_both=[("Japan", "India")]),
}


def build(supply: list[dict], competitor_rows: list[dict], sub_rows: list[dict], corpus: set[str],
          params: dict = SETS["dev"], allow_empty: bool = False) -> list[dict]:
    """The questions of one set, with answers computed from these tables. gold/ gives the answer key;
    scripts/supply_ceiling.py passes the same tables read from the graph."""
    missing = {k for r in supply for k in (r["supplier"], r["customer"])} - set(ENTITIES)
    if missing:
        sys.exit(f"no display name for {sorted(missing)}")
    suppliers, customers = defaultdict(set), defaultdict(set)      # customer -> suppliers, supplier -> customers
    for r in supply:
        suppliers[r["customer"]].add(r["supplier"])
        customers[r["supplier"]].add(r["customer"])
    competitors = defaultdict(set)
    for r in competitor_rows:
        competitors[r["company"]].add(r["competitor"])
    subs_in = defaultdict(set)                                       # jurisdiction -> parent tickers
    for s in sub_rows:
        subs_in[s["jurisdiction"]].add(s["parent_ticker"])
    P = params
    qs: list[dict] = []

    def add(qtype: str, hops: int, text: str, answer: set[str], path: str) -> None:
        assert answer or allow_empty, text
        qs.append({"id": f"{P['prefix']}{len(qs) + 1:03d}", "type": qtype, "hops": hops, "question": text,
                   "answer_kind": "organization", "answer": sorted((ent(k) for k in answer), key=lambda a: a["name"]),
                   "gold_path": path})

    named_as = ("suppliers, foundries, memory makers, contract manufacturers or assembly and test providers")
    for t in P["suppliers_of"]:
        add("suppliers_of", 1, f"Which {named_as} does {SHORT[t]} name in its 10-K?",
            {s for s in suppliers[t]}, f"(s)-[:SUPPLIER_OF]->({t})")
    for s in P["customers_of_supplier"]:
        add("customers_of_supplier", 1,
            f"According to their filings, which companies in the corpus buy wafers, chips or services from {SHORT[s]}?",
            customers[s] & corpus, f"({s})-[:SUPPLIER_OF]->(c), c in corpus")
    for t in P["named_customers"]:
        add("named_customers", 1, f"Which customers or distributors does {SHORT[t]} name in its 10-K?",
            customers[t], f"({t})-[:SUPPLIER_OF]->(c)")
    for c in P["sells_to"]:
        add("sells_to", 1, f"Which companies in the corpus name {SHORT[c]} as a customer?",
            suppliers[c] & corpus, f"(s)-[:SUPPLIER_OF]->({c}), s in corpus")
    for t, s in P["competitor_uses_supplier"]:
        add("competitor_uses_supplier", 2,
            f"Which of the companies {SHORT[t]} names as competitors in its 10-K use {SHORT[s]}?",
            competitors[t] & customers[s], f"({t})-[:COMPETES_WITH]->(c)<-[:SUPPLIER_OF]-({s})")
    for t in P["shared_supplier_competitors"]:
        shared = {s for c in competitors[t] for s in suppliers[c]} & suppliers[t]
        add("shared_supplier_competitors", 2,
            f"Which of {SHORT[t]}'s suppliers also supply a company that {SHORT[t]} names as a competitor?",
            shared, f"(s)-[:SUPPLIER_OF]->({t})-[:COMPETES_WITH]->(c)<-[:SUPPLIER_OF]-(s)")
    for a, b in P["shared_supplier"]:
        add("shared_supplier", 1, f"Which suppliers are named by both {SHORT[a]} and {SHORT[b]}?",
            suppliers[a] & suppliers[b], f"({a})<-[:SUPPLIER_OF]-(s)-[:SUPPLIER_OF]->({b})")
    for t in P["sells_to_suppliers_foundry"]:
        foundries = {r["supplier"] for r in supply if r["customer"] == t and r["kind"] == "foundry"}
        add("sells_to_suppliers_foundry", 2,
            f"Which companies in the corpus name one of {SHORT[t]}'s foundries as a customer?",
            {s for f in foundries for s in suppliers[f]} & corpus,
            f"(x)-[:SUPPLIER_OF]->(f)-[:SUPPLIER_OF {{foundry}}]->({t}), x in corpus")
    for t, j in P["competitor_subsidiary"]:
        add("competitor_subsidiary", 2,
            f"Which of the companies {SHORT[t]} names as competitors in its 10-K have a subsidiary in {j}?",
            competitors[t] & subs_in[j], f"({t})-[:COMPETES_WITH]->(c)<-[:SUBSIDIARY_OF]-(s {{{j}}})")
    for s, j in P["supplier_customer_subsidiary"]:
        add("supplier_customer_subsidiary", 2,
            f"Which companies in the corpus that use {SHORT[s]} have a subsidiary in {j}?",
            customers[s] & corpus & subs_in[j], f"({s})-[:SUPPLIER_OF]->(c)<-[:SUBSIDIARY_OF]-(s {{{j}}})")
    for j1, j2 in P["subsidiary_both"]:
        add("subsidiary_both", 1, f"Which companies in the corpus have subsidiaries in both {j1} and {j2}?",
            subs_in[j1] & subs_in[j2], f"(c)<-[:SUBSIDIARY_OF]-(s {{{j1}}}), (c)<-[:SUBSIDIARY_OF]-(s {{{j2}}})")
    return qs


def main() -> int:
    corpus = register_corpus()
    for name, params in SETS.items():
        qs = build(load("supply.csv"), load("competitors.csv"), load("subsidiaries.csv"), corpus, params)
        out = PROJECT_ROOT / "eval" / params["out"]
        with out.open("w") as fh:
            for q in qs:
                fh.write(json.dumps(q) + "\n")
        print(f"\n{name}:")
        for q in qs:
            print(f"{q['id']} {q['hops']} {q['type']:30} {len(q['answer']):2}  {q['question'][:80]}")
        print(f"{len(qs)} questions -> {out.relative_to(PROJECT_ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
