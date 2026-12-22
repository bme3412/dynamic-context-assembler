"""The graph's ceiling: an exact traversal per templated question type, with no model in the loop.

What a perfect query over the extracted graph returns. Used by scripts/graph_ceiling.py and the API.
"""

from __future__ import annotations

import re

from .graph import Graph
from .graph_search import link

ROLE = {"chief executive officer": re.compile(r"\bCEO\b|chief executive", re.IGNORECASE),
        "chief financial officer": re.compile(r"\bCFO\b|chief financial", re.IGNORECASE)}


def answer_keys(q: dict, g: Graph) -> list[str]:
    seeds = link(q["question"], g)
    if not seeds:
        return []
    x = seeds[0]
    corpus = set(g.corpus_key)
    t = q["type"]

    def directors(c):
        return {e["head_key"] for e in g.in_edges[c] if e["relation"] == "DIRECTOR_OF"}

    def boards(p):
        return {e["tail_key"] for e in g.out_edges[p] if e["relation"] == "DIRECTOR_OF"} & corpus

    def subs_in(c, j):
        out, frontier, seen = set(), [c], {c}
        while frontier:
            nxt = []
            for parent in frontier:
                for e in g.in_edges[parent]:
                    if e["relation"] == "SUBSIDIARY_OF" and e["head_key"] not in seen:
                        seen.add(e["head_key"])
                        nxt.append(e["head_key"])
                        if e["jurisdiction"] == j:
                            out.add(e["head_key"])
            frontier = nxt
        return out

    def competitors(c):
        return {e["tail_key"] for e in g.out_edges[c] if e["relation"] == "COMPETES_WITH"} & corpus - {c}

    j = re.search(r"(?:organized in|subsidiary in) ([A-Z][\w .'-]+?)\?$", q["question"])
    j = j.group(1) if j else None
    if t == "board":
        keys = directors(x)
    elif t == "officer":
        rx = next(r for k, r in ROLE.items() if k in q["question"])
        keys = {e["head_key"] for e in g.in_edges[x] if e["relation"] == "OFFICER_OF" and rx.search(e.get("title") or "")}
    elif t == "shared_director":
        keys = {c for p in directors(x) for c in boards(p)} - {x}
    elif t == "officer_on_board":
        officers = {e["head_key"] for e in g.in_edges[x] if e["relation"] == "OFFICER_OF"}
        keys = {c for p in officers for c in boards(p)} - {x}
    elif t == "subsidiary":
        keys = subs_in(x, j)
    elif t == "director_elsewhere_subsidiary":
        keys = {p for p in directors(x) if any(subs_in(c, j) for c in boards(p) - {x})}
    elif t == "competitor_director_elsewhere":
        keys = {p for c in competitors(x) for p in directors(c) if boards(p) - {c, x}}
    elif t == "competitor_shared_director":
        comps = competitors(x)
        keys = {d for c in comps for p in directors(c) for d in boards(p)} - comps - {x}
    else:
        keys = set()
    return sorted(keys, key=g.name)




def answer(q: dict, g: Graph) -> list[str]:
    return [g.name(k) for k in answer_keys(q, g)]
