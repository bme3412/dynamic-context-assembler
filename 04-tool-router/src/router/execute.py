"""Run a plan on the graph: plain set operations, no model."""

from __future__ import annotations

from .graph import Graph
from .plan import ALL, Competitors, Customers, HasSubsidiaryIn, Intersect, Plan, Suppliers, UsesSupplier


def run(p: Plan, g: Graph) -> set[str]:
    cur = set(g.dataset) if p.start == ALL else {p.start}
    for step in p.steps:
        if isinstance(step, (Suppliers, Customers)):
            links = g.suppliers if isinstance(step, Suppliers) else g.customers
            cur = {y for x in cur for y, k in links.get(x, ()) if step.kind is None or k == step.kind}
            if step.only_dataset:
                cur &= g.dataset
        elif isinstance(step, Competitors):
            cur = {c for x in cur for c in g.competitors.get(x, ())}
        elif isinstance(step, HasSubsidiaryIn):
            cur &= g.subs_in.get(step.jurisdiction, set())
        elif isinstance(step, UsesSupplier):
            cur &= {c for c, _ in g.customers.get(step.supplier, ())}
        elif isinstance(step, Intersect):
            cur &= run(step.other, g)
    return cur
