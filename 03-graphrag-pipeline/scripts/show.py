"""Look at one entity in the graph: its aliases and every edge in or out, with the evidence.

    uv run python scripts/show.py KLAC              # a corpus company by ticker
    uv run python scripts/show.py "Wallace"         # people or companies whose name or alias matches
    uv run python scripts/show.py "Wallace" --all   # include subsidiaries and every edge (default: 25)
"""

from __future__ import annotations

import argparse
import sys

from graphrag.db import connect


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("query")
    ap.add_argument("--all", action="store_true")
    args = ap.parse_args()
    conn = connect()
    rows = conn.execute(
        "SELECT DISTINCT e.id, e.type, e.name, e.ticker, e.key FROM graphrag.entities e "
        "LEFT JOIN graphrag.aliases a ON a.entity_id = e.id "
        "WHERE e.ticker = upper(%(q)s) OR e.name ILIKE %(p)s OR a.alias ILIKE %(p)s ORDER BY e.type, e.name LIMIT 10",
        {"q": args.query, "p": f"%{args.query}%"}).fetchall()
    if not rows:
        print("no match")
        return 1
    limit = None if args.all else 25
    for eid, etype, name, ticker, key in rows:
        aliases = [a for (a,) in conn.execute(
            "SELECT alias FROM graphrag.aliases WHERE entity_id = %s ORDER BY alias", (eid,)).fetchall()]
        print(f"\n{name} ({etype}{', ' + ticker if ticker else ''}) [{key}]")
        print(f"  aliases: {' | '.join(aliases[:12])}{' …' if len(aliases) > 12 else ''}")
        edges = conn.execute(
            """SELECT CASE WHEN g.src_id = %(id)s THEN '->' ELSE '<-' END, g.rel,
                      o.name, g.props, replace(g.evidence, E'\\n', ' / ')
               FROM graphrag.edges g JOIN graphrag.entities o
                 ON o.id = CASE WHEN g.src_id = %(id)s THEN g.dst_id ELSE g.src_id END
               WHERE (g.src_id = %(id)s OR g.dst_id = %(id)s)
                 AND (%(all)s OR g.rel <> 'SUBSIDIARY_OF' OR g.src_id = %(id)s)
               ORDER BY g.rel, o.name""", {"id": eid, "all": args.all}).fetchall()
        seen = set()
        for d, rel, other, props, ev in edges:
            if (d, rel, other) in seen:
                continue
            seen.add((d, rel, other))
            extra = f" {props}" if props else ""
            print(f"  {d} {rel:13} {other}{extra}   «{ev[:80]}»")
            if limit and len(seen) >= limit:
                print("  …")
                break
    return 0


if __name__ == "__main__":
    sys.exit(main())
