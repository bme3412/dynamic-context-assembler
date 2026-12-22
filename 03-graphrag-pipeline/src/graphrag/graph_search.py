"""Local graph search: link the question to corpus companies, expand along the graph, and hand the model the
facts found, each one traceable to the sentence it was extracted from.

Expansion from the seed companies, the same for every question:
  hop 1  everything touching a seed: its directors and officers, subsidiaries (nested ones too), the
         companies it names as competitors, customers, suppliers, auditor
  hop 2  every other board seat and office of those people; the directors of the named competitors
  hop 3  every other board seat of the competitors' directors; for each company reached at hop 2 or 3, the
         jurisdictions it has subsidiaries in (a summary line, not every subsidiary)
"""

from __future__ import annotations

import re
from collections import defaultdict

from .graph import PERSON_RELS, Graph
from .resolve import BRAND_ALIASES, loose_key
from .text import fold


def link(question: str, g: Graph) -> list[str]:
    """Corpus companies named in the question, matched on their name without legal suffix.

    If no full name matches, short names are tried: a brand alias ('onsemi', 'TI') or a name's first word when
    no other corpus company shares it ('Micron', 'Lattice'). The eval questions all use full names, so this
    fallback only changes questions typed in by hand."""
    q = " " + " ".join(re.findall(r"[a-z0-9]+", fold(question).lower().replace("&", " and "))) + " "
    hits = []
    for t, c in g.corpus.items():
        forms = {loose_key(c["name"]), t.lower()} if len(t) > 2 else {loose_key(c["name"])}
        if any(f and f" {f} " in q for f in forms):
            hits.append(f"company:{c['cik']}")
    if hits:
        return hits
    firsts = {}
    for t, c in g.corpus.items():
        firsts.setdefault(loose_key(c["name"]).split()[0], []).append(t)
    for t, c in g.corpus.items():
        short = {a for a, tk in BRAND_ALIASES.items() if tk == t}
        first = loose_key(c["name"]).split()[0]
        if len(first) >= 4 and len(firsts[first]) == 1:
            short.add(first)
        if any(f" {a} " in q for a in short):
            hits.append(f"company:{c['cik']}")
    return hits


def expand(g: Graph, seeds: list[str]) -> list[dict]:
    """The edges of the neighbourhood, de-duplicated by (head, relation, tail)."""
    picked: dict[tuple, dict] = {}

    def take(e: dict) -> None:
        k = (e["head_key"], e["relation"], e["tail_key"])
        if k in picked:
            picked[k]["chunks"].add(e["chunk_id"])
        else:
            picked[k] = {**e, "chunks": {e["chunk_id"]}}

    people, competitors, reached = set(), set(), set()
    for s in seeds:
        for e in g.in_edges[s]:
            take(e)
            if e["relation"] in PERSON_RELS:
                people.add(e["head_key"])
        frontier, seen = [s], {s}
        while frontier:  # nested subsidiaries
            nxt = []
            for parent in frontier:
                for e in g.in_edges[parent]:
                    if e["relation"] == "SUBSIDIARY_OF" and e["head_key"] not in seen:
                        take(e)
                        seen.add(e["head_key"])
                        nxt.append(e["head_key"])
            frontier = nxt
        for e in g.out_edges[s]:
            take(e)
            if e["relation"] == "COMPETES_WITH":
                competitors.add(e["tail_key"])
    for p in people:
        for e in g.out_edges[p]:
            take(e)
            reached.add(e["tail_key"])
    comp_people = set()
    for c in competitors:
        for e in g.in_edges[c]:
            if e["relation"] in PERSON_RELS:
                take(e)
                comp_people.add(e["head_key"])
        reached.add(c)
    for p in comp_people:
        for e in g.out_edges[p]:
            if e["relation"] == "DIRECTOR_OF":
                take(e)
                reached.add(e["tail_key"])
    edges = list(picked.values())
    for c in sorted(reached - set(seeds)):
        subs = [e for e in g.in_edges[c] if e["relation"] == "SUBSIDIARY_OF"]
        if subs:
            edges.append({"summary": True, "head_key": c, "relation": "HAS_SUBSIDIARIES_IN",
                          "jurisdictions": sorted({e["jurisdiction"] for e in subs if e["jurisdiction"]}),
                          "chunks": {e["chunk_id"] for e in subs}})
    return edges


def render(g: Graph, edges: list[dict]) -> tuple[str, dict[str, list[str]]]:
    """Numbered fact lines, and fact id -> source chunk ids."""
    def nm(k: str) -> str:
        return g.name(k) + (" [in corpus]" if k in g.corpus_key else "")

    lines, sources = [], {}
    order = {"DIRECTOR_OF": 0, "OFFICER_OF": 1, "COMPETES_WITH": 2, "SUBSIDIARY_OF": 3, "HAS_SUBSIDIARIES_IN": 4}
    for i, e in enumerate(sorted(edges, key=lambda e: (order.get(e["relation"], 5), g.name(e["head_key"]),
                                                      g.name(e.get("tail_key", ""))))):
        fid = f"f{i + 1}"
        if e.get("summary"):
            text = f"{nm(e['head_key'])} has subsidiaries in: {', '.join(e['jurisdictions']) or 'unknown places'}"
        else:
            extra = ""
            if e.get("title"):
                extra = f" (title: {e['title']})"
            if e["relation"] == "SUBSIDIARY_OF" and e.get("jurisdiction"):
                extra = f" (incorporated in {e['jurisdiction']})"
            text = f"{nm(e['head_key'])} {e['relation']} {nm(e['tail_key'])}{extra}"
        lines.append(f"[{fid}] {text}")
        sources[fid] = sorted(e["chunks"])
    return "\n".join(lines), sources


def neighbourhood(question: str, g: Graph) -> dict:
    seeds = link(question, g)
    edges = expand(g, seeds)
    facts, sources = render(g, edges)
    return {"seeds": [g.name(s) for s in seeds], "facts": facts, "sources": sources, "n_facts": len(edges)}


def stats(edges: list[dict]) -> dict:
    out = defaultdict(int)
    for e in edges:
        out[e["relation"]] += 1
    return dict(out)
