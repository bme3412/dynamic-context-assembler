"""Phase 6: resolve extracted names into entities and load the graph into Postgres.

    uv run python scripts/build_graph.py

Reads the cached extractions (data/extractions/v4), keeps relations that pass `usable` and `grounded`,
resolves companies and people (graphrag.resolve), replaces the graph in Postgres (entities other than the
corpus filers, edges, mentions, aliases), and reports person resolution against Form 4 owner CIKs, next to
exact-string matching as the no-resolution baseline.
"""

from __future__ import annotations

import csv
import sys
from collections import Counter, defaultdict
from math import comb

from psycopg.types.json import Jsonb

from graphrag.config import PROJECT_ROOT
from graphrag.db import apply_schema, connect
from graphrag.evaluate import person_matches
from graphrag.graph import PERSON_RELS, build, load_corpus

DATA, GOLD = PROJECT_ROOT / "data", PROJECT_ROOT / "gold"
def main() -> int:
    g = build(resolve=True)
    corpus, edgar, index, rels, names = g.corpus, load_corpus()[1], g.index, g.edges, g.names
    dropped = g.dropped
    filer_key = {t: f"company:{c['cik']}" for t, c in corpus.items()}
    person_rels = [r for r in rels if r["relation"] in PERSON_RELS]
    clusters = g.person_clusters

    # 3. Load.
    conn = connect(autocommit=False)
    apply_schema(conn)
    with conn.transaction():
        for t in ("edges", "mentions", "aliases"):
            conn.execute(f"DELETE FROM graphrag.{t}")
        conn.execute("DELETE FROM graphrag.entities WHERE id NOT IN (SELECT company_id FROM graphrag.filings)")
        for t, c in corpus.items():
            conn.execute("UPDATE graphrag.entities SET key = %s WHERE cik = %s", (filer_key[t], c["cik"]))
        ids: dict[str, int] = {k: i for k, i in conn.execute(
            "SELECT key, id FROM graphrag.entities WHERE key IS NOT NULL").fetchall()}

        def entity(key: str, name: str, etype: str) -> int:
            if key not in ids:
                cik = key.split(":", 1)[1] if key.startswith("company:") and not key.startswith("company:name:") else None
                ticker = next((e["ticker"] for e in edgar if str(e["cik"]) == cik), None) if cik else None
                ids[key] = conn.execute(
                    "INSERT INTO graphrag.entities (type, name, cik, ticker, key) VALUES (%s, %s, %s, %s, %s) "
                    "RETURNING id", (etype, index.names.get(key, name), cik, ticker, key)).fetchone()[0]
            return ids[key]

        aliases, mention_rows, edge_rows = set(), set(), []
        for r in rels:
            etype = "person" if r["relation"] in PERSON_RELS else "company"
            h = entity(r["head_key"], names.get(r["head_key"], r["head"]), etype)
            t = entity(r["tail_key"], r["tail"], "company")
            props = {}
            if r.get("title"):
                props["title"] = r["title"]
            if r.get("kind"):
                props["kind"] = r["kind"]             # from the supply pass: foundry, memory, customer, ...
            if r.get("stated_as"):
                props["stated_as"] = r["stated_as"]   # extracted as a customer, stored as supply
            if r.get("jurisdiction"):
                props["jurisdiction"] = r["jurisdiction"]
                props["jurisdiction_raw"] = r["jurisdiction_raw"]
            edge_rows.append((h, r["relation"], t, Jsonb(props), r["evidence"], r["chunk_id"]))
            for eid, text in ((h, r["head"]), (t, r["tail"])):
                aliases.add((eid, text))
                mention_rows.add((r["chunk_id"], eid, text))
        with conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO graphrag.edges (src_id, rel, dst_id, props, evidence, source_chunk_id) "
                "VALUES (%s, %s, %s, %s, %s, %s) ON CONFLICT DO NOTHING", edge_rows)
            cur.executemany("INSERT INTO graphrag.aliases VALUES (%s, %s) ON CONFLICT DO NOTHING", sorted(aliases))
            cur.executemany("INSERT INTO graphrag.mentions VALUES (%s, %s, %s) ON CONFLICT DO NOTHING",
                            sorted(mention_rows))
    conn.commit()

    counts = dict(conn.execute("SELECT type, count(*) FROM graphrag.entities GROUP BY type").fetchall())
    n_edges = conn.execute("SELECT count(*) FROM graphrag.edges").fetchone()[0]
    by_rel = conn.execute("SELECT rel, count(*) FROM graphrag.edges GROUP BY rel ORDER BY 2 DESC").fetchall()
    print(f"kept {len(rels):,} relations; dropped " + ", ".join(f"{v} {k}" for k, v in dropped.items()))
    print(f"graph: {counts.get('company', 0):,} companies, {counts.get('person', 0):,} people, {n_edges:,} edges "
          f"({', '.join(f'{r} {n}' for r, n in by_rel)})")

    # 4. Person resolution against Form 4 owner CIKs.
    report_resolution(person_rels, clusters, corpus)
    return 0


def report_resolution(person_rels: list[dict], clusters: list[int], corpus: dict) -> None:
    roles = list(csv.DictReader((GOLD / "roles.csv").open()))
    by_issuer = defaultdict(list)
    for g in roles:
        by_issuer[f"company:{corpus[g['issuer_ticker']]['cik']}"].append(g)

    labels = []
    for r in person_rels:
        cands = [g for g in by_issuer.get(r["tail_key"], []) if person_matches(r["head"], g["owner_name_raw"])]
        if not cands:
            cands = [g for g in by_issuer.get(r["tail_key"], [])
                     if person_matches(r["head"], g["owner_name_raw"], allow_surname_only=True)]
        labels.append(cands[0]["owner_cik"] if len({g["owner_cik"] for g in cands}) == 1 else None)

    def pairwise(cluster_of: list) -> tuple[float, float, int, int]:
        idx = [i for i, lab in enumerate(labels) if lab]
        joint = Counter((cluster_of[i], labels[i]) for i in idx)
        by_c = Counter(cluster_of[i] for i in idx)
        by_l = Counter(labels[i] for i in idx)
        tp = sum(comb(n, 2) for n in joint.values())
        pred, gold = sum(comb(n, 2) for n in by_c.values()), sum(comb(n, 2) for n in by_l.values())
        people_split = sum(1 for lab in by_l if len({cluster_of[i] for i in idx if labels[i] == lab}) > 1)
        clusters_merged = sum(1 for c in by_c if len({labels[i] for i in idx if cluster_of[i] == c}) > 1)
        return tp / max(pred, 1), tp / max(gold, 1), people_split, clusters_merged

    exact = [" ".join(r["head"].split()) for r in person_rels]
    n_lab = sum(1 for lab in labels if lab)
    print(f"\nPerson resolution, {n_lab:,} of {len(labels):,} person mentions labelled with a Form 4 owner CIK "
          f"({len({lab for lab in labels if lab})} people):")
    print(f"{'':22} {'pair precision':>14} {'pair recall':>11} {'people split':>12} {'wrong merges':>12}")
    for name, cl in (("exact string", exact), ("resolved", clusters)):
        p, rc, split, merged = pairwise(cl)
        print(f"{name:22} {p:14.3f} {rc:11.3f} {split:12} {merged:12}")
    idx = [i for i, lab in enumerate(labels) if lab]
    split_ex = defaultdict(set)
    for i in idx:
        split_ex[labels[i]].add((clusters[i], person_rels[i]["head"]))
    shown = 0
    for parts in split_ex.values():
        if len({c for c, _ in parts}) > 1 and shown < 8:
            print("  split:", sorted({n for _, n in parts}))
            shown += 1
    merged_ex = defaultdict(set)
    for i in idx:
        merged_ex[clusters[i]].add((labels[i], person_rels[i]["head"]))
    for parts in merged_ex.values():
        if len({lab for lab, _ in parts}) > 1:
            print("  wrong merge:", sorted({n for _, n in parts}))


if __name__ == "__main__":
    sys.exit(main())
