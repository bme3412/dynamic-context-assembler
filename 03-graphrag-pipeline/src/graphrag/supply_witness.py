"""Fact chains for the supply and geography questions: for each answer, the graph edges that make it one.

The perfect query (scripts/supply_ceiling.py) computes these answers from the graph in Postgres; this walks the
same templates over the in-memory graph the Postgres load is built from, and keeps the edges it used, so the site
can draw the chain and open the sentence behind each link. The question's parameters are read from its gold_path,
e.g. "(NVDA)-[:COMPETES_WITH]->(c)<-[:SUPPLIER_OF]-(TSMC)".
"""

from __future__ import annotations

import re
from collections import defaultdict

from .evaluate import name_matches
from .graph import Graph
from .supply_entities import ENTITIES

VARIABLES = {"s", "c", "x", "f"}


class SupplyWitness:
    def __init__(self, g: Graph):
        self.g = g
        self._ident: dict[str, str | None] = {}
        self.keys = defaultdict(set)                       # answer-key id -> graph keys
        self.sup = defaultdict(list)                       # (supplier id, customer id) -> SUPPLIER_OF edges
        self.comp = {}                                     # (company id, competitor id) -> COMPETES_WITH edge
        for e in g.edges:
            if e["relation"] not in ("SUPPLIER_OF", "COMPETES_WITH"):
                continue
            a, b = self.ident(e["head_key"]), self.ident(e["tail_key"])
            if not (a and b):
                continue
            self.keys[a].add(e["head_key"])
            self.keys[b].add(e["tail_key"])
            if e["relation"] == "SUPPLIER_OF":
                self.sup[(a, b)].append(e)
            elif e["head_key"] in g.corpus_key and e["tail_key"] in g.corpus_key:
                self.comp.setdefault((a, b), e)
        for k, t in g.corpus_key.items():
            self.keys[t].add(k)

    def ident(self, key: str) -> str | None:
        """The answer key's id for a graph entity: its ticker for a corpus company, else the entity whose
        name or alias matches (as scripts/supply_ceiling.py maps them)."""
        if key not in self._ident:
            t = self.g.corpus_key.get(key)
            if t:
                self._ident[key] = t
            else:
                name = self.g.name(key)
                self._ident[key] = next((k for k, (n, al) in ENTITIES.items()
                                         if any(name_matches(name, x) for x in [n, *al])), None)
        return self._ident[key]

    def _supply(self, supplier: str, customer: str, kind: str | None = None) -> dict | None:
        es = self.sup.get((supplier, customer), [])
        if kind:
            es = [e for e in es if e.get("kind") == kind]
        return es[0] if es else None

    def _sub_chain(self, company: str, j: str) -> list[dict]:
        """Edges from a subsidiary in jurisdiction j up to the company (nested ones included), or []."""
        for top in self.keys.get(company, ()):
            frontier, back = [top], {top: None}
            while frontier:
                nxt = []
                for parent in frontier:
                    for e in self.g.in_edges[parent]:
                        if e["relation"] == "SUBSIDIARY_OF" and e["head_key"] not in back:
                            back[e["head_key"]] = e
                            nxt.append(e["head_key"])
                            if e["jurisdiction"] == j:
                                chain, cur = [], e["head_key"]
                                while back[cur]:
                                    chain.append(back[cur])
                                    cur = back[cur]["tail_key"]
                                return chain[::-1]
                frontier = nxt
        return []

    def explain(self, q: dict, answer_id: str) -> tuple[str | None, list[list[dict]]]:
        """(the graph key the chain starts from, its legs) for one answer, or (None, []). A leg is the edges in
        order from the start; only "subsidiaries in both" has two, one per country."""
        names = [n for n in re.findall(r"\(([^)]+?)(?: \{[^}]*\})?\)", q["gold_path"]) if n not in VARIABLES]
        places = re.findall(r"\{([^}]*)\}", q["gold_path"])
        js = [p for p in places if p != "foundry"]
        t, a = q["type"], answer_id
        p = names[0] if names else None
        sup, comp = self._supply, lambda x, y: self.comp.get((x, y))
        edges: list[dict | None]
        if t == "suppliers_of":
            edges = [sup(a, p)]
        elif t in ("customers_of_supplier", "named_customers"):
            edges = [sup(p, a)]
        elif t == "sells_to":
            edges = [sup(a, p)]
        elif t == "competitor_uses_supplier":
            edges = [comp(p, a), sup(names[1], a)]
        elif t == "shared_supplier_competitors":
            c = next((c for (x, c) in self.comp if x == p and sup(a, c)), None)
            edges = [sup(a, p), comp(p, c), sup(a, c)] if c else [None]
        elif t == "shared_supplier":
            edges = [sup(a, names[0]), sup(a, names[1])]
        elif t == "sells_to_suppliers_foundry":
            f = next((s for (s, cu), es in self.sup.items() if cu == p and any(e.get("kind") == "foundry" for e in es)
                      and sup(a, s)), None)
            edges = [sup(f, p, "foundry"), sup(a, f)] if f else [None]
        elif t == "competitor_subsidiary":
            edges = [comp(p, a), *(self._sub_chain(a, js[0]) or [None])]
        elif t == "supplier_customer_subsidiary":
            edges = [sup(p, a), *(self._sub_chain(a, js[0]) or [None])]
        elif t == "subsidiary_both":
            legs = [self._sub_chain(a, js[0]), self._sub_chain(a, js[1])]
            start = next(iter(self.keys.get(a, ())), None)
            return (start, legs) if start and all(legs) else (None, [])
        else:
            return None, []
        if not edges or any(e is None for e in edges):
            return None, []
        # Start from the company the question names when the first edge touches it, else from the answer.
        first = edges[0]
        start_ids = {self.ident(first["head_key"]): first["head_key"], self.ident(first["tail_key"]): first["tail_key"]}
        start = start_ids.get(p) or start_ids.get(a)
        return start, [edges]
