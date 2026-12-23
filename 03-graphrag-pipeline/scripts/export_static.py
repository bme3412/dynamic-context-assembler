"""Export everything the front end reads into static JSON, for the stored-answers demo.

    uv run python scripts/export_static.py            # -> apps/web/public/data/

Writes the same responses the API serves (graphrag.service), so the static site shows exactly what was
measured, with no API, database or model key behind it:

    meta.json, comparison.json
    question/<id>.json               every eval question (71 on boards, 53 on supply and geography)
    entity/<sha1(key)[:16]>.json     every person and company in the graph
    chunk/<id>.json                  every passage those pages can open

Questions typed in by hand still need the API; the static site says so. The output is generated, so it is
git-ignored and uploaded with the deploy.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
import time

from graphrag.config import PROJECT_ROOT
from graphrag.service import Service

OUT = PROJECT_ROOT / "apps" / "web" / "public" / "data"


def entity_file(key: str) -> str:
    return hashlib.sha1(key.encode()).hexdigest()[:16]


def chunks_in(obj, found: set[str]) -> None:
    """Collect every chunk id an API response can open: evidence, passages, links in chains and paths."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == "chunk" and isinstance(v, str):
                found.add(v)
            elif k == "passages" and isinstance(v, list):
                found.update(p["id"] for p in v if isinstance(p, dict) and "id" in p)
            else:
                chunks_in(v, found)
    elif isinstance(obj, list):
        for v in obj:
            chunks_in(v, found)


def write(path, data) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    path.write_text(text)
    return len(text.encode())


def main() -> int:
    t0 = time.perf_counter()
    svc = Service()
    if OUT.exists():
        shutil.rmtree(OUT)
    size, chunks = 0, set()

    size += write(OUT / "meta.json", {**svc.meta(), "static": True})
    size += write(OUT / "comparison.json", svc.comparison())
    for q in svc.questions:
        r = svc.question(q["id"])
        chunks_in(r, chunks)
        size += write(OUT / "question" / f"{q['id']}.json", r)

    keys = sorted(svc.entity_edges)
    seen_files = {}
    for key in keys:
        f = entity_file(key)
        if f in seen_files:
            raise SystemExit(f"hash collision: {key} and {seen_files[f]}")
        seen_files[f] = key
        e = svc.entity(key)
        chunks_in(e, chunks)
        size += write(OUT / "entity" / f"{f}.json", e)

    for cid in sorted(chunks):
        size += write(OUT / "chunk" / f"{cid}.json", svc.chunk(cid))

    print(f"{len(svc.questions)} questions, {len(keys):,} entities, {len(chunks):,} passages; "
          f"{size / 1e6:.1f} MB in {OUT.relative_to(PROJECT_ROOT)} ({time.perf_counter() - t0:.0f}s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
