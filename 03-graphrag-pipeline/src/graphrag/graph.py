"""The graph as records: one function builds it from the cached extractions, for both the Postgres load
(scripts/build_graph.py) and in-memory graph search, so the two can't drift apart.

`build(resolve=False)` keys every person by the exact string the extractor wrote: the no-resolution
ablation. Companies are resolved either way, because linking a question to its companies needs them.
"""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field

from . import extract_supply
from .config import PROJECT_ROOT
from .extract import cache_path, grounded, usable
from .gold import normalize_jurisdiction
from .resolve import CompanyIndex, Mention, canonical_name, company_key, looks_like_org, resolve_people, unlisted_key

DATA = PROJECT_ROOT / "data"
PERSON_RELS = ("DIRECTOR_OF", "OFFICER_OF")
CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")


def clean(s: str | None) -> str | None:
    """The extractor sometimes rewrites bullets as control characters; Postgres text can't hold NUL."""
    return CONTROL.sub(" ", s).strip() if s else s


@dataclass
class Graph:
    index: CompanyIndex
    corpus: dict[str, dict]                                   # ticker -> {cik, name}
    edges: list[dict]                                         # one per kept relation
    names: dict[str, str]                                     # entity key -> display name
    dropped: Counter = field(default_factory=Counter)
    person_clusters: list = field(default_factory=list)       # cluster per person relation, for scoring
    out_edges: dict = field(default_factory=lambda: defaultdict(list))
    in_edges: dict = field(default_factory=lambda: defaultdict(list))

    def __post_init__(self):
        for e in self.edges:
            self.out_edges[e["head_key"]].append(e)
            self.in_edges[e["tail_key"]].append(e)
        self.corpus_key = {f"company:{c['cik']}": t for t, c in self.corpus.items()}

    def name(self, key: str) -> str:
        return self.names.get(key) or self.index.names.get(key) or key.split(":", 2)[-1]


def load_corpus() -> tuple[dict, list]:
    manifest = [json.loads(line) for line in (DATA / "manifest.jsonl").open()]
    corpus = {r["ticker"]: {"cik": str(r["cik"]), "name": r["company"]} for r in manifest}
    edgar = [{"cik": e["cik_str"], "ticker": e["ticker"], "title": e["title"]}
             for e in json.load((DATA / "raw/www.sec.gov/files/company_tickers.json").open()).values()]
    return corpus, edgar


def build(resolve: bool = True) -> Graph:
    corpus, edgar = load_corpus()
    index = CompanyIndex(corpus, edgar)
    chunks = {c["id"]: c for c in map(json.loads, (DATA / "chunks.jsonl").open())}

    rels, dropped = [], Counter()
    for cid, c in chunks.items():
        found = json.loads(cache_path(cid).read_text())["relations"]
        supply = extract_supply.cache_path(cid)
        if supply.exists():
            # The supply pass read this chunk: its links (with a kind) replace the general pass's supply links.
            found = [x for x in found if x["relation"] not in ("SUPPLIER_OF", "CUSTOMER_OF")] + \
                extract_supply.as_relations(json.loads(supply.read_text()), corpus[c["ticker"]]["name"])
        for rel in found:
            if not usable(rel, c["form"]):
                dropped["COMPETES_WITH from a proxy"] += 1
            elif not grounded(rel, c["text"]):
                dropped["not supported by the chunk text"] += 1
            elif rel["relation"] in PERSON_RELS and looks_like_org(rel["head"]):
                dropped["company or group in a person slot"] += 1
            else:
                r = {**rel, "head": clean(rel["head"]), "tail": clean(rel["tail"]),
                     "evidence": clean(rel["evidence"]), "chunk_id": cid, "filer": c["ticker"]}
                if r["relation"] == "CUSTOMER_OF":
                    # One direction for every supply link: 'KLA's customer TSMC' is stored as TSMC <- KLA,
                    # i.e. KLA SUPPLIER_OF TSMC, so a query never has to look in two relations.
                    r.update(relation="SUPPLIER_OF", head=r["tail"], tail=r["head"], stated_as="CUSTOMER_OF")
                r["title"] = clean(rel.get("title"))
                j = clean(rel.get("jurisdiction"))
                r["jurisdiction"] = normalize_jurisdiction(j) if j else None
                r["jurisdiction_raw"] = j
                rels.append(r)
    for r in rels:
        r["tail_key"] = company_key(index, r["tail"])
        if r["relation"] == "SUBSIDIARY_OF":
            r["head_key"] = company_key(index, r["head"], parent=r["tail_key"])
        elif r["relation"] not in PERSON_RELS:
            r["head_key"] = company_key(index, r["head"])
    # Unlisted companies outside Exhibit 21 merge by loose name ('Samsung Electronics Co., Ltd.' = 'Samsung
    # Electronics'). Exhibit 21 entities keep their strict keys: 'Broadcom Corporation' is not Broadcom Inc.
    sub_keys = {r[k] for r in rels if r["relation"] == "SUBSIDIARY_OF" for k in ("head_key", "tail_key")}
    unlisted = defaultdict(list)
    for r in rels:
        for k, n in (("head_key", "head"), ("tail_key", "tail")):
            if k in r and r[k].startswith("company:name:") and r[k] not in sub_keys:
                r[k] = unlisted_key(r[n])
                unlisted[r[k]].append(r[n])

    person_rels = [r for r in rels if r["relation"] in PERSON_RELS]
    if resolve:
        clusters = resolve_people([Mention(r["head"], r["filer"], {r["tail_key"]}) for r in person_rels])
    else:
        exact = {}
        clusters = [exact.setdefault(" ".join(r["head"].split()), len(exact)) for r in person_rels]
    members = defaultdict(list)
    for r, cl in zip(person_rels, clusters, strict=True):
        members[cl].append(r["head"])
    order = sorted(members, key=lambda c: (canonical_name(members[c]), c))
    pkey = {cl: f"person:{i}" for i, cl in enumerate(order)}
    names = {pkey[cl]: canonical_name(ns) for cl, ns in members.items()}
    # A merged unlisted company is named by its fullest spelling.
    names |= {k: max(ns, key=lambda n: (len(n), n)) for k, ns in unlisted.items()}
    for r, cl in zip(person_rels, clusters, strict=True):
        r["head_key"] = pkey[cl]
    for r in rels:
        if r["relation"] == "SUBSIDIARY_OF":
            names.setdefault(r["head_key"], r["head"])
        names.setdefault(r["tail_key"], index.names.get(r["tail_key"], r["tail"]))
        names.setdefault(r["head_key"], index.names.get(r["head_key"], r["head"]))
    return Graph(index, corpus, rels, names, dropped, clusters)
