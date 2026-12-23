"""What the front end needs, computed from the files the pipeline wrote.

The 71 eval questions are served from the stored results (results/baseline_k10.jsonl, graph.jsonl, sql.jsonl:
the first run of each mode), so browsing them costs nothing and shows exactly what was measured. The 53 supply
and geography questions (31 dev, 22 held out) come from the runs of the current graph and prompt (SUPPLY_RUNS),
with the perfect query's answers from results/supply_ceiling*.jsonl. A question
typed in is answered live by all three modes, which calls the OpenAI API.
"""

from __future__ import annotations

import csv
import json
import re
import statistics
import threading
from collections import defaultdict, deque

from .answer import answer as rag_answer
from .answer import answer_from_facts
from .ceiling import answer_keys as ceiling_keys
from .ceiling import explain
from .config import PROJECT_ROOT, SETTINGS
from .db import connect
from .evaluate import score
from .graph import PERSON_RELS, Graph, build
from .graph_search import expand, link, render
from .report import TYPE_ORDER
from .resolve import person_tokens
from .supply_witness import SupplyWitness
from .text import fold
from .text2sql import answer_sql

DATA, GOLD, RESULTS, EVAL = (PROJECT_ROOT / p for p in ("data", "gold", "results", "eval"))
MODES = {"rag": "baseline_k10", "graph": "graph", "sql": "sql"}
# The stored run of each mode for the supply questions: dev set, then held out. RAG doesn't read the graph, so its
# first runs stand; graph search and text-to-SQL are the runs after the supply pass and the prompt change.
SUPPLY_RUNS = {"rag": ("baseline_k10_supply", "baseline_k10_heldout_before"),
               "graph": ("graph_supply_v2", "graph_heldout_after"),
               "sql": ("sql_supply_v3", "sql_heldout_after")}
SUPPLY_TYPES = {  # id -> (label, source of the answer key)
    "suppliers_of": ("Suppliers a company names", "hand-labelled 10-K supply sentences"),
    "customers_of_supplier": ("Who buys from a supplier", "hand-labelled 10-K supply sentences"),
    "named_customers": ("Customers a company names", "hand-labelled 10-K supply sentences"),
    "sells_to": ("Who sells to a customer", "hand-labelled 10-K supply sentences"),
    "shared_supplier": ("Suppliers two companies share", "hand-labelled 10-K supply sentences"),
    "subsidiary_both": ("Subsidiaries in two countries", "Exhibit 21"),
    "competitor_uses_supplier": ("Competitors that use a supplier", "hand-labelled competitors + supply sentences"),
    "shared_supplier_competitors": ("Suppliers shared with competitors", "hand-labelled competitors + supply sentences"),
    "sells_to_suppliers_foundry": ("Sellers to a company's foundries", "hand-labelled 10-K supply sentences"),
    "competitor_subsidiary": ("Competitors with a subsidiary in a country", "hand-labelled competitors + Exhibit 21"),
    "supplier_customer_subsidiary": ("A supplier's customers in a country", "supply sentences + Exhibit 21"),
}
# A supply link's kind, shown beside it in a chain: "supplier to (foundry)".
KIND_LABEL = {"foundry": "foundry", "assembly_test": "assembly and test", "memory": "memory",
              "contract_manufacturer": "contract manufacturer", "distributor": "distributor",
              "equipment": "equipment"}
TYPE_LABELS: dict[str, str] = {
    "board": "Board members", "officer": "CEO or CFO", "lookup_consultant": "Compensation consultant",
    "lookup_solicitor": "Proxy solicitor", "shared_director": "Shared board members",
    "officer_on_board": "Executives on other boards", "subsidiary": "Subsidiaries in a country",
    "director_elsewhere_subsidiary": "Directors elsewhere, by subsidiary",
    "competitor_director_elsewhere": "Competitors' directors elsewhere",
    "competitor_shared_director": "Competitors' board links",
}
SOURCES = {
    "board": "Form 3/4 insider filings", "officer": "Form 3/4 insider filings",
    "shared_director": "Form 3/4 insider filings", "officer_on_board": "Form 3/4 insider filings",
    "subsidiary": "Exhibit 21", "director_elsewhere_subsidiary": "Form 3/4 + Exhibit 21",
    "competitor_director_elsewhere": "hand-labelled competitors + Form 3/4",
    "competitor_shared_director": "hand-labelled competitors + Form 3/4",
    "lookup_consultant": "the company’s proxy, labelled by hand", "lookup_solicitor": "the company’s proxy, labelled by hand",
}


KEEP_CASE = {"NVIDIA", "AMD", "KLA", "ON", "NXP", "MACOM", "II", "VI", "LLC", "LLP", "PLC", "AG", "SE", "N.V.", "B.V.",
             "IBM", "HP", "ASML", "TSMC", "PBC", "KPMG", "PWC", "EY", "US", "USA", "UK"}


def pretty(name: str) -> str:
    """EDGAR's 'APPLIED MATERIALS INC /DE' -> 'Applied Materials Inc'. Names in mixed case are kept."""
    name = re.sub(r"\s*/[A-Z]{2}/?$", "", name).strip().rstrip(",")  # EDGAR state tags: INC/DE, INC /DE
    if any(c.islower() for c in name):
        return name
    return " ".join(w if w in KEEP_CASE else w.capitalize() for w in name.split())


def _jsonl(path):
    return [json.loads(line) for line in path.open()]


class Service:
    def __init__(self):
        self.questions = [{**q, "set": "boards"} for q in _jsonl(EVAL / "questions.jsonl")]
        for f, held in (("supply_questions.jsonl", False), ("supply_questions_heldout.jsonl", True)):
            self.questions += [{**q, "set": "supply", "heldout": held} for q in _jsonl(EVAL / f)]
        self.qby = {q["id"]: q for q in self.questions}
        self.results = {m: {r["id"]: r for r in _jsonl(RESULTS / f"{f}.jsonl")} for m, f in MODES.items()}
        for m, files in SUPPLY_RUNS.items():
            for f in files:
                self.results[m].update({r["id"]: r for r in _jsonl(RESULTS / f"{f}.jsonl")})
        self.supply_ceiling = {r["id"]: r for f in ("supply_ceiling.jsonl", "supply_ceiling_heldout.jsonl")
                               for r in _jsonl(RESULTS / f)}
        self.manifest = _jsonl(DATA / "manifest.jsonl")
        self.company_name = {r["ticker"]: r["company"] for r in self.manifest}
        self.chunks = {c["id"]: c for c in map(json.loads, (DATA / "chunks.jsonl").open())}
        for c in self.chunks.values():
            c["header"] = f"{pretty(self.company_name[c['ticker']])} · {c['form']} · {c['section']}"
        self.filing = {}
        for r in self.manifest:
            if r["kind"] in ("10-K", "DEF 14A", "EX-21"):
                self.filing[(r["accession"], r["document"])] = r
        self.people = {r["owner_cik"]: r["owner_name_raw"] for r in csv.DictReader((GOLD / "roles.csv").open())}
        self.companies = {r["cik"]: {"name": r["name"], "ticker": r["ticker"]}
                          for r in csv.DictReader((GOLD / "companies.csv").open())}
        self.g: Graph = build(resolve=True)
        self.entity_edges = defaultdict(list)
        for e in self.g.edges:
            self.entity_edges[e["head_key"]].append(e)
            self.entity_edges[e["tail_key"]].append(e)
        self.corpus = [f"{c['name']} ({t})" for t, c in sorted(self.g.corpus.items())]
        self.witness = SupplyWitness(self.g)
        self._rag = None
        self._rag_lock = threading.Lock()
        self._live_cache: dict[str, dict] = {}

    # --- metadata and comparison -------------------------------------------------------------

    def meta(self) -> dict:
        qs = [{"id": q["id"], "text": q["question"], "type": q["type"], "hops": q["hops"], "set": q["set"],
               "heldout": q.get("heldout", False), "label": self._label(q["type"]),
               "f1": {m: round(self.results[m][q["id"]]["f1"], 2) for m in MODES}}
              for q in self.questions]
        counts = defaultdict(int)
        for h, rel, t, c in {(e["head_key"], e["relation"], e["tail_key"], e["chunk_id"]) for e in self.g.edges}:
            counts[rel] += 1
        return {
            "questions": qs,
            "types": [{"id": t, "label": self._label(t), "set": "boards" if t in TYPE_LABELS else "supply",
                       "hops": next(q["hops"] for q in self.questions if q["type"] == t)}
                      for t in [*TYPE_ORDER, *SUPPLY_TYPES]],
            "companies": [{"ticker": t, "name": pretty(c["name"]), "key": f"company:{c['cik']}"}
                          for t, c in sorted(self.g.corpus.items())],
            "stats": {"chunks": len(self.chunks), "companies": len({k for k in self.g.names if k.startswith("company:")}),
                      "people": len({e["head_key"] for e in self.g.edges if e["relation"] in PERSON_RELS}),
                      "edges": len({(e["head_key"], e["relation"], e["tail_key"], e["chunk_id"]) for e in self.g.edges}),
                      "by_relation": dict(counts)},
            "model": SETTINGS.llm_model,
            "default": "s021",
        }

    @staticmethod
    def _label(t: str) -> str:
        return TYPE_LABELS[t] if t in TYPE_LABELS else SUPPLY_TYPES[t][0]

    def comparison(self) -> dict:
        def runs(name):
            paths = sorted(RESULTS.glob(f"{name}*.jsonl"))
            keep = [p for p in paths if p.name in (f"{name}.jsonl", f"{name}_r2.jsonl", f"{name}_r3.jsonl")]
            return [_jsonl(p) for p in keep]

        def mean(xs):
            xs = list(xs)
            return statistics.mean(xs) if xs else None  # unrounded: the page rounds once

        out = {"modes": [], "types": []}
        boards = [q for q in self.questions if q["set"] == "boards"]
        ceil = {q["id"]: score(q, [self.g.name(k) for k in ceiling_keys(q, self.g)], self.people, self.companies).f1
                for q in boards}
        groups = {"hop1": lambda q: q["hops"] == 1 and not q["type"].startswith("lookup"),
                  "lookups": lambda q: q["type"].startswith("lookup"), "hop2": lambda q: q["hops"] == 2,
                  "hop3": lambda q: q["hops"] == 3, "all": lambda q: True}
        for mode, name, label in (("rag", "baseline_k10", "Search the filings"), ("graph", "graph", "Walk the graph"),
                                  ("sql", "sql", "Query the graph (SQL)")):
            rs = runs(name)
            row = {"mode": mode, "label": label, "runs": len(rs)}
            for gname, pred in groups.items():
                row[gname] = mean(mean(r["f1"] for r in run if pred(self.qby[r["id"]])) for run in rs)
            alls = [statistics.mean(r["f1"] for r in run) for run in rs]
            flat = [r for run in rs for r in run]
            row["range"] = [min(alls), max(alls)]
            row["tokens"] = round(statistics.mean(r["input_tokens"] + r["output_tokens"] for r in flat))
            row["p50_ms"] = round(statistics.median(r["retrieval_ms"] + r["llm_ms"] for r in flat))
            row["by_type"] = {t: mean(mean(r["f1"] for r in run if r["type"] == t) for run in rs) for t in TYPE_ORDER}
            out["modes"].append(row)
        crow = {"mode": "ceiling", "label": "Perfect query", "runs": 1}
        for gname, pred in groups.items():
            crow[gname] = mean(ceil[q["id"]] for q in boards if pred(q))
        crow["by_type"] = {t: mean(ceil[q["id"]] for q in boards if q["type"] == t) for t in TYPE_ORDER}
        out["modes"].append(crow)
        rag_runs, sql_runs = runs("baseline_k10"), runs("sql")

        def f1(rs, qid):
            return statistics.mean(next(r["f1"] for r in run if r["id"] == qid) for run in rs)

        out["routing"] = mean(f1(rag_runs, q["id"]) if q["hops"] == 1 else f1(sql_runs, q["id"]) for q in boards)
        out["types"] = [{"id": t, "label": TYPE_LABELS[t], "n": sum(q["type"] == t for q in boards),
                         "hops": next(q["hops"] for q in boards if q["type"] == t)} for t in TYPE_ORDER]
        out["supply"] = self._supply_comparison(runs, mean)
        return out

    def _supply_comparison(self, runs, mean) -> dict:
        """The supply questions by mode: dev and held out, each the mean over the stored runs (up to three)."""
        supply = [q for q in self.questions if q["set"] == "supply"]
        groups = {"dev": lambda q: not q["heldout"], "heldout": lambda q: q["heldout"],
                  "hop1": lambda q: q["hops"] == 1, "hop2": lambda q: q["hops"] == 2}
        labels = {"rag": "Search the filings", "graph": "Walk the graph", "sql": "Query the graph (SQL)"}
        modes = []
        for mode, (dev, held) in SUPPLY_RUNS.items():
            n_dev, n_held = sum(not q["heldout"] for q in supply), sum(q["heldout"] for q in supply)
            dev_runs = [r for r in runs(dev) if len(r) == n_dev]        # complete runs only
            held_runs = [r for r in runs(held) if len(r) == n_held]
            row = {"mode": mode, "label": labels[mode], "runs": min(len(dev_runs), len(held_runs))}
            pairs = list(zip(dev_runs, held_runs))           # run i of dev with run i of held out
            for g, pred in groups.items():
                row[g] = mean(mean(r["f1"] for r in d + h if pred(self.qby[r["id"]])) for d, h in pairs)
            held_means = [statistics.mean(r["f1"] for r in h) for h in held_runs]
            row["heldout_range"] = [min(held_means), max(held_means)]
            row["by_type"] = {t: mean(mean(r["f1"] for r in d + h if r["type"] == t) for d, h in pairs)
                              for t in SUPPLY_TYPES}
            modes.append(row)
        crow = {"mode": "ceiling", "label": "Perfect query", "runs": 1}
        for g, pred in groups.items():
            crow[g] = mean(self.supply_ceiling[q["id"]]["f1"] for q in supply if pred(q))
        crow["by_type"] = {t: mean(self.supply_ceiling[q["id"]]["f1"] for q in supply if q["type"] == t)
                           for t in SUPPLY_TYPES}
        modes.append(crow)
        types = [{"id": t, "label": v[0], "n": sum(q["type"] == t for q in supply),
                  "hops": next(q["hops"] for q in supply if q["type"] == t)} for t, v in SUPPLY_TYPES.items()]
        return {"modes": modes, "types": types, "n_dev": sum(not q["heldout"] for q in supply),
                "n_heldout": sum(q["heldout"] for q in supply)}

    # --- one question ------------------------------------------------------------------------

    def question(self, qid: str) -> dict:
        q = self.qby.get(qid)
        if q is None:
            raise KeyError(qid)
        seeds = link(q["question"], self.g)
        hood = expand(self.g, seeds)
        source = SOURCES[q["type"]] if q["type"] in SOURCES else SUPPLY_TYPES[q["type"]][1]
        out = {"id": qid, "text": q["question"], "type": q["type"], "label": self._label(q["type"]), "hops": q["hops"],
               "set": q["set"], "heldout": q.get("heldout", False),
               "gold": {"answers": [a["name"] for a in q["answer"]], "path": q["gold_path"], "source": source},
               "seeds": [self._node(s) for s in seeds], "modes": {}}
        rag = self.results["rag"][qid]
        out["modes"]["rag"] = {**self._graded(rag), "passages": [self._passage(c) for c in rag["retrieved"]],
                               "reasoning": rag["reasoning"]}
        gr = self.results["graph"][qid]
        out["modes"]["graph"] = {**self._graded(gr), "n_facts": gr["n_facts"], "reasoning": gr["reasoning"],
                                 "paths": self._paths(seeds, hood, [p for p in gr["predicted"]])}
        sq = self.results["sql"][qid]
        out["modes"]["sql"] = {**self._graded(sq), "sql": sq["sql"], "attempts": sq["attempts"], "error": sq["error"],
                               "n_rows": sq["n_rows"], "columns": sq.get("columns", []), "rows": sq.get("rows", []),
                               "paths": self._paths(seeds, hood, sq["predicted"])}
        if q["set"] == "supply":
            c = self.supply_ceiling[qid]
            ok = {m[0] for m in c["matched"]}
            out["chains"] = []
            for a in q["answer"]:
                start, legs = self.witness.explain(q, a["id"].removeprefix("org:"))
                if start:  # two legs ("subsidiaries in both"): a gap, then the second from the same company
                    segs = [s for i, leg in enumerate(legs) for s in ([{"gap": True}] if i else []) + self._chain(start, leg)]
                    out["chains"].append({"answer": a["name"], "correct": True, "segments": segs})
            out["ceiling"] = {"answers": [{"name": n, "key": None, "correct": n in ok} for n in c["answers"]],
                              "paths": [], "f1": c["f1"], "missed": c["missed"], "applies": True}
            return out
        keys = ceiling_keys(q, self.g)
        names = [self.g.name(k) for k in keys]
        s = score(q, names, self.people, self.companies)
        out["chains"] = [{"answer": self.g.name(k), "correct": any(m[0] == self.g.name(k) for m in s.matched),
                          "segments": self._chain(seeds[0], explain(q, self.g, k))}
                         for k in keys] if seeds else []
        out["ceiling"] = {"answers": [{"name": n, "key": k, "correct": any(m[0] == n for m in s.matched)}
                                      for n, k in zip(names, keys, strict=True)],
                          "paths": self._paths(seeds, hood, names),
                          "f1": s.f1, "missed": s.missed, "applies": not q["type"].startswith("lookup")}
        return out

    def _graded(self, r: dict) -> dict:
        ok = {m[0] for m in r["matched"]}
        return {"answers": [{"name": p, "correct": p in ok} for p in r["predicted"]], "missed": r["missed"],
                "f1": r["f1"], "precision": r["precision"], "recall": r["recall"],
                "tokens": r["input_tokens"] + r["output_tokens"], "ms": r["retrieval_ms"] + r["llm_ms"]}

    # --- graph paths -------------------------------------------------------------------------

    def _node(self, key: str) -> dict:
        kind = "person" if key.startswith("person:") else "company"
        name = self.g.name(key)
        return {"key": key, "name": pretty(name) if kind == "company" else name, "kind": kind,
                "corpus": key in self.g.corpus_key,
                "ticker": self.g.corpus_key.get(key)}

    def _find(self, name: str, keys: set[str]) -> str | None:
        """The entity in the neighbourhood that an answer names: exact display name, then folded."""
        exact = [k for k in keys if self.g.name(k) == name]
        if exact:
            return exact[0]
        n = " ".join(fold(name).lower().split())
        folded = [k for k in keys if " ".join(fold(self.g.name(k)).lower().split()) == n]
        if folded:
            return folded[0]
        if name.split() and keys:  # a person written differently: same surname and first name
            given, sur = person_tokens(name)
            for k in keys:
                if k.startswith("person:"):
                    g2, s2 = person_tokens(self.g.name(k))
                    if sur and s2 == sur and given and g2 and given[0][:3] == g2[0][:3]:
                        return k
        return None

    def _chain(self, start: str, edges: list[dict]) -> list[dict]:
        """A witness chain as one row read left to right from the company the question names:
        nodes, and between them links that say which way the relation runs."""
        if not edges:
            return []
        segs, cur = [{"node": self._node(start)}], start
        for e in edges:
            link = {"rel": e["relation"], "evidence": e["evidence"], "chunk": e["chunk_id"],
                    "title": e.get("title") or KIND_LABEL.get(e.get("kind") or ""), "jurisdiction": e.get("jurisdiction")}
            if e["tail_key"] == cur:
                segs += [{"link": {**link, "dir": "back"}}, {"node": self._node(e["head_key"])}]
                cur = e["head_key"]
            elif e["head_key"] == cur:
                segs += [{"link": {**link, "dir": "forward"}}, {"node": self._node(e["tail_key"])}]
                cur = e["tail_key"]
            else:  # not connected to the last node: start the row again from this edge
                segs += [{"gap": True}, {"node": self._node(e["head_key"])}, {"link": {**link, "dir": "forward"}},
                         {"node": self._node(e["tail_key"])}]
                cur = e["tail_key"]
        return segs

    def _step(self, e: dict) -> dict:
        return {"from": self._node(e["head_key"]), "rel": e["relation"], "to": self._node(e["tail_key"]),
                "title": e.get("title"), "jurisdiction": e.get("jurisdiction"),
                "evidence": e["evidence"], "chunk": e["chunk_id"]}

    def _paths(self, seeds: list[str], hood: list[dict], answers: list[str]) -> list[dict]:
        """For each answer: the shortest path from a seed company to it through the neighbourhood, and the
        answer's other edges there (its other boards, for instance), which is usually the rest of the reason."""
        edges = [e for e in hood if not e.get("summary")]
        adj = defaultdict(list)
        for e in edges:
            adj[e["head_key"]].append((e["tail_key"], e))
            adj[e["tail_key"]].append((e["head_key"], e))
        keys = set(adj)
        out = []
        for name in answers:
            target = self._find(name, keys)
            item = {"answer": name, "node": self._node(target) if target else None, "path": [], "context": []}
            if target:
                prev = {s: None for s in seeds if s in adj}
                dq = deque(prev)
                while dq and target not in prev:
                    cur = dq.popleft()
                    for nxt, e in adj[cur]:
                        if nxt not in prev:
                            prev[nxt] = (cur, e)
                            dq.append(nxt)
                path, cur = [], target
                while prev.get(cur):
                    cur, e = prev[cur]
                    path.append(self._step(e))
                item["path"] = path[::-1]
                ctx = [self._step(e) for _, e in adj[target] if e["relation"] in ("DIRECTOR_OF", "OFFICER_OF")]
                seen, uniq = set(), []
                for s in ctx:
                    k = (s["from"]["key"], s["rel"], s["to"]["key"])
                    if k not in seen and k not in {(p["from"]["key"], p["rel"], p["to"]["key"]) for p in item["path"]}:
                        seen.add(k)
                        uniq.append(s)
                item["context"] = uniq[:6]
            out.append(item)
        return out

    # --- entities and passages ---------------------------------------------------------------

    def entity(self, key: str) -> dict:
        if key not in self.entity_edges and key not in self.g.names:
            raise KeyError(key)
        groups: dict[tuple, dict] = {}
        for e in self.entity_edges[key]:
            out_edge = e["head_key"] == key
            other = e["tail_key"] if out_edge else e["head_key"]
            k = (e["relation"], out_edge, other)
            gr = groups.setdefault(k, {"rel": e["relation"], "direction": "out" if out_edge else "in",
                                       "other": self._node(other), "title": e.get("title"),
                                       "jurisdiction": e.get("jurisdiction"), "evidence": []})
            if len(gr["evidence"]) < 4:
                gr["evidence"].append({"text": e["evidence"], "chunk": e["chunk_id"],
                                       "filer": self.chunks[e["chunk_id"]]["ticker"],
                                       "form": self.chunks[e["chunk_id"]]["form"]})
        aliases = sorted({e["head"] if e["head_key"] == key else e["tail"] for e in self.entity_edges[key]})
        order = {"DIRECTOR_OF": 0, "OFFICER_OF": 1, "COMPETES_WITH": 2, "CUSTOMER_OF": 3, "SUPPLIER_OF": 4,
                 "AUDITED_BY": 5, "SUBSIDIARY_OF": 6}
        rows = sorted(groups.values(), key=lambda r: (order.get(r["rel"], 9), r["direction"], r["other"]["name"]))
        return {**self._node(key), "aliases": aliases[:20], "edges": rows[:300], "n_edges": len(rows)}

    def _passage(self, cid: str) -> dict:
        c = self.chunks[cid]
        return {"id": cid, "ticker": c["ticker"], "form": c["form"], "section": c["section"], "header": c["header"],
                "text": c["text"]}

    def chunk(self, cid: str) -> dict:
        c = self.chunks.get(cid)
        if c is None:
            raise KeyError(cid)
        f = self.filing.get((c["accession"], c["document"]), {})
        return {**self._passage(cid), "company": pretty(self.company_name[c["ticker"]]), "accession": c["accession"],
                "filed": f.get("filed"), "url": f.get("url"), "start": c["start_char"], "end": c["end_char"]}

    # --- live questions ----------------------------------------------------------------------

    def _rag_index(self):
        with self._rag_lock:
            if self._rag is None:
                from .retrieve import BM25, Embedder, HybridRetriever, index_text
                ids = list(self.chunks)
                bm25 = BM25(ids, [index_text(self.company_name[self.chunks[i]["ticker"]], self.chunks[i]["form"],
                                             self.chunks[i]["section"], self.chunks[i]["text"]) for i in ids])
                self._rag = HybridRetriever(connect(), Embedder(), bm25)
            return self._rag

    def warm_up(self) -> None:
        self._rag_index().search("Who serves on the board of directors of NVIDIA Corp?", k=10)

    def ask(self, text: str) -> dict:
        text = " ".join(text.split())[:400]
        if text in self._live_cache:
            return {**self._live_cache[text], "cached": True}
        seeds = link(text, self.g)
        hood = expand(self.g, seeds)
        facts, _ = render(self.g, hood)
        out = {"id": None, "text": text, "type": None, "label": "Your question", "hops": None, "gold": None,
               "seeds": [self._node(s) for s in seeds], "modes": {}, "ceiling": None, "chains": []}

        hits = self._rag_index().search(text, k=10)["hits"]
        ctx = [self.chunks[h.chunk_id] for h in hits]
        a = rag_answer(text, ctx, self.corpus)
        out["modes"]["rag"] = {**self._live(a), "passages": [self._passage(c["id"]) for c in ctx],
                               "reasoning": a["reasoning"]}
        if seeds:
            a = answer_from_facts(text, facts, self.corpus)
            out["modes"]["graph"] = {**self._live(a), "n_facts": len(hood), "reasoning": a["reasoning"],
                                     "paths": self._paths(seeds, hood, [e["name"] for e in a["answers"]])}
        else:
            out["modes"]["graph"] = {**self._live({"answers": [], "input_tokens": 0, "output_tokens": 0, "llm_ms": 0}),
                                     "n_facts": 0, "reasoning": "", "paths": [],
                                     "note": "The question names none of the 26 corpus companies, so graph search has "
                                             "nowhere to start."}
        a = answer_sql(text, connect(), [f"{t} = {c['name']}" for t, c in sorted(self.g.corpus.items())])
        out["modes"]["sql"] = {**self._live(a), "sql": a["sql"], "attempts": len(a["attempts"]), "error": a["error"],
                               "n_rows": a["n_rows"], "columns": a["columns"], "rows": a["rows"],
                               "paths": self._paths(seeds, hood, [e["name"] for e in a["answers"]]) if seeds else []}
        self._live_cache[text] = out
        return {**out, "cached": False}

    @staticmethod
    def _live(a: dict) -> dict:
        return {"answers": [{"name": e["name"], "correct": None} for e in a["answers"]], "missed": [], "f1": None,
                "precision": None, "recall": None, "tokens": a["input_tokens"] + a["output_tokens"],
                "ms": a["llm_ms"]}
