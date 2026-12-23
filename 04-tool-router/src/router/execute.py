"""Run a plan on the graph: plain set operations, no model."""

from __future__ import annotations

from .graph import Graph
from .plan import ALL, Filter, Hop, Intersect, Plan


def run(p: Plan, g: Graph) -> set[str]:
    cur = set(g.dataset) if p.start == ALL else {p.start}
    for step in p.steps:
        if isinstance(step, Hop):
            if step.rel == "competitors":
                nxt = {c for x in cur for c in g.competitors.get(x, ())}
            else:
                links = g.suppliers if step.rel == "suppliers" else g.customers
                nxt = {y for x in cur for y, k in links.get(x, ()) if step.kind is None or k == step.kind}
            cur = nxt & g.dataset if step.only_dataset else nxt
        elif isinstance(step, Filter):
            if step.has_subsidiary_in is not None:
                cur &= g.subs_in.get(step.has_subsidiary_in, set())
            else:
                cur &= {c for c, _ in g.customers.get(step.uses_supplier, ())}
        elif isinstance(step, Intersect):
            cur &= run(step.other, g)
    return cur
