"""The supply fact chains on a small graph: each answer's witness edges, in the order the template walks them."""

from collections import Counter

from graphrag.graph import Graph
from graphrag.resolve import CompanyIndex
from graphrag.supply_witness import SupplyWitness


def edge(h, rel, t, kind=None, jurisdiction=None):
    return {"head_key": h, "relation": rel, "tail_key": t, "kind": kind, "jurisdiction": jurisdiction,
            "evidence": f"{h} {rel} {t}", "chunk_id": "c1", "title": None}


def graph(edges):
    corpus = {"NVDA": {"cik": "1", "name": "NVIDIA Corp"}, "AMD": {"cik": "2", "name": "Advanced Micro Devices Inc"},
              "INTC": {"cik": "3", "name": "Intel Corp"}}
    names = {"company:1": "NVIDIA CORP", "company:2": "ADVANCED MICRO DEVICES INC", "company:3": "INTEL CORP",
             "company:tsmc": "TAIWAN SEMICONDUCTOR MANUFACTURING CO LTD", "company:sub": "AMD (Shanghai) Co. Ltd."}
    return Graph(index=CompanyIndex.__new__(CompanyIndex), corpus=corpus, edges=edges, names=names, dropped=Counter())


EDGES = [edge("company:tsmc", "SUPPLIER_OF", "company:1", "foundry"),
         edge("company:tsmc", "SUPPLIER_OF", "company:2", "foundry"),
         edge("company:1", "COMPETES_WITH", "company:2"), edge("company:1", "COMPETES_WITH", "company:3"),
         edge("company:sub", "SUBSIDIARY_OF", "company:2", jurisdiction="China")]


def test_competitor_uses_supplier():
    w = SupplyWitness(graph(EDGES))
    q = {"type": "competitor_uses_supplier", "gold_path": "(NVDA)-[:COMPETES_WITH]->(c)<-[:SUPPLIER_OF]-(TSMC)"}
    start, legs = w.explain(q, "AMD")
    assert start == "company:1"
    assert [(e["head_key"], e["relation"], e["tail_key"]) for e in legs[0]] == [
        ("company:1", "COMPETES_WITH", "company:2"), ("company:tsmc", "SUPPLIER_OF", "company:2")]
    assert w.explain(q, "INTC") == (None, [])      # Intel competes, but TSMC doesn't supply it here


def test_customers_of_a_supplier_outside_the_corpus():
    w = SupplyWitness(graph(EDGES))
    q = {"type": "customers_of_supplier", "gold_path": "(TSMC)-[:SUPPLIER_OF]->(c), c in corpus"}
    start, legs = w.explain(q, "NVDA")
    assert start == "company:tsmc" and legs[0][0]["tail_key"] == "company:1"


def test_competitor_subsidiary():
    w = SupplyWitness(graph(EDGES))
    q = {"type": "competitor_subsidiary", "gold_path": "(NVDA)-[:COMPETES_WITH]->(c)<-[:SUBSIDIARY_OF]-(s {China})"}
    start, legs = w.explain(q, "AMD")
    assert start == "company:1" and [e["relation"] for e in legs[0]] == ["COMPETES_WITH", "SUBSIDIARY_OF"]
