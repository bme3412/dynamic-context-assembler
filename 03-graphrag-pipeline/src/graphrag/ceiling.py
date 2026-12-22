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


def explain(q: dict, g: Graph, key: str) -> list[dict]:
    """The edges that make `key` an answer, in the order the question's traversal walks them: the
    witness of the exact traversal. Each edge carries its evidence and source chunk. Empty if the
    traversal doesn't reach `key` (or the type has none)."""
    seeds = link(q["question"], g)
    if not seeds:
        return []
    x = seeds[0]
    corpus = set(g.corpus_key)
    t = q["type"]
    j = re.search(r"(?:organized in|subsidiary in) ([A-Z][\w .'-]+?)\?$", q["question"])
    j = j.group(1) if j else None

    def edge(head, rel, tail):
        return next((e for e in g.out_edges[head] if e["relation"] == rel and e["tail_key"] == tail), None)

    def boards(p):
        return [e for e in g.out_edges[p] if e["relation"] == "DIRECTOR_OF" and e["tail_key"] in corpus]

    def directors(c):
        return [e for e in g.in_edges[c] if e["relation"] == "DIRECTOR_OF"]

    def sub_chain(top, j):
        """Edges from a subsidiary in jurisdiction j up to `top` (nested ones included), or []."""
        frontier, back = [top], {top: None}
        while frontier:
            nxt = []
            for parent in frontier:
                for e in g.in_edges[parent]:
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

    if t == "board":
        e = edge(key, "DIRECTOR_OF", x)
        return [e] if e else []
    if t == "officer":
        e = edge(key, "OFFICER_OF", x)
        return [e] if e else []
    if t == "shared_director":
        for d in directors(x):
            e2 = edge(d["head_key"], "DIRECTOR_OF", key)
            if e2:
                return [d, e2]
    if t == "officer_on_board":
        for o in g.in_edges[x]:
            if o["relation"] == "OFFICER_OF":
                e2 = edge(o["head_key"], "DIRECTOR_OF", key)
                if e2:
                    return [o, e2]
    if t == "subsidiary":
        frontier, back = [x], {x: None}
        while frontier:
            nxt = []
            for parent in frontier:
                for e in g.in_edges[parent]:
                    if e["relation"] == "SUBSIDIARY_OF" and e["head_key"] not in back:
                        back[e["head_key"]] = e
                        nxt.append(e["head_key"])
            frontier = nxt
        chain, cur = [], key
        while back.get(cur):
            chain.append(back[cur])
            cur = back[cur]["tail_key"]
        return chain[::-1]
    if t == "director_elsewhere_subsidiary":
        d = edge(key, "DIRECTOR_OF", x)
        for b in boards(key):
            if b["tail_key"] != x and (subs := sub_chain(b["tail_key"], j)):
                return [d, b, *subs] if d else []
    if t in ("competitor_director_elsewhere", "competitor_shared_director"):
        for c in g.out_edges[x]:
            if c["relation"] != "COMPETES_WITH" or c["tail_key"] not in corpus or c["tail_key"] == x:
                continue
            for d in directors(c["tail_key"]):
                p = d["head_key"]
                if t == "competitor_director_elsewhere" and p == key:
                    other = next((b for b in boards(p) if b["tail_key"] not in (c["tail_key"], x)), None)
                    if other:
                        return [c, d, other]
                if t == "competitor_shared_director":
                    b = edge(p, "DIRECTOR_OF", key)
                    if b:
                        return [c, d, b]
    return []


def answer(q: dict, g: Graph) -> list[str]:
    return [g.name(k) for k in answer_keys(q, g)]
