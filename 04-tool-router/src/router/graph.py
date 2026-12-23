"""The facts a plan can reach, read once from project 03's graph and keyed by answer-key ids.

Three relations, read the same way 03's ceiling (scripts/supply_ceiling.py) reads them:
- supply links, from the `graphrag.supply` view: (supplier, customer, kind), both ends mapped to ids;
- competitors, from COMPETES_WITH edges between two of the 26 dataset companies;
- subsidiaries, from the `graphrag.subsidiaries` view (nested ones included) under a dataset company.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

import psycopg

from .config import DATABASE_URL
from .entities import DATASET, key_of

DATASET_IDS = "SELECT company_id FROM graphrag.filings"


@dataclass
class Graph:
    suppliers: dict[str, set[tuple[str, str]]] = field(default_factory=lambda: defaultdict(set))  # customer -> (supplier, kind)
    customers: dict[str, set[tuple[str, str]]] = field(default_factory=lambda: defaultdict(set))  # supplier -> (customer, kind)
    competitors: dict[str, set[str]] = field(default_factory=lambda: defaultdict(set))   # company -> named competitors
    subs_in: dict[str, set[str]] = field(default_factory=lambda: defaultdict(set))       # jurisdiction -> companies
    dataset: frozenset[str] = DATASET
    unnamed: int = 0      # supply links with an end the answer key can't name ('Customer A')

    def add_supply(self, supplier: str, customer: str, kind: str = "") -> None:
        self.suppliers[customer].add((supplier, kind))
        self.customers[supplier].add((customer, kind))

    @property
    def jurisdictions(self) -> list[str]:
        return sorted(self.subs_in)


def connect() -> psycopg.Connection:
    return psycopg.connect(DATABASE_URL, autocommit=True)


def load(conn: psycopg.Connection | None = None) -> Graph:
    conn = conn or connect()
    g = Graph()
    for sn, st, cn, ct, kind in conn.execute(
            "SELECT s.name, s.ticker, c.name, c.ticker, v.kind FROM graphrag.supply v "
            "JOIN graphrag.entities s ON s.id = v.supplier_id JOIN graphrag.entities c ON c.id = v.customer_id"):
        a, b = key_of(sn, st), key_of(cn, ct)
        if a and b:
            g.add_supply(a, b, kind or "")
        else:
            g.unnamed += 1
    for a, b in conn.execute(
            f"SELECT DISTINCT s.ticker, c.ticker FROM graphrag.edges e JOIN graphrag.entities s ON s.id = e.src_id "
            f"JOIN graphrag.entities c ON c.id = e.dst_id WHERE e.rel = 'COMPETES_WITH' "
            f"AND s.id IN ({DATASET_IDS}) AND c.id IN ({DATASET_IDS})"):
        g.competitors[a].add(b)
    for t, j in conn.execute(
            f"SELECT DISTINCT p.ticker, v.jurisdiction FROM graphrag.subsidiaries v "
            f"JOIN graphrag.entities p ON p.id = v.parent_id "
            f"WHERE v.parent_id IN ({DATASET_IDS}) AND v.jurisdiction IS NOT NULL"):
        g.subs_in[j].add(t)
    return g
