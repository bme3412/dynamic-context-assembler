"""Phase 4: write companies, filings and chunks (with bge-small embeddings) to Postgres.

    uv run python scripts/load_chunks.py

Embeddings are cached in data/embeddings.npz keyed by chunk id, so a rerun only embeds new chunks.
Company identity comes from the manifest (EDGAR's tickers file), which is pipeline input, not gold.
"""

from __future__ import annotations

import json
import sys
import time

import numpy as np

from graphrag.config import PROJECT_ROOT
from graphrag.db import apply_schema, connect
from graphrag.retrieve import Embedder, index_text

MANIFEST = PROJECT_ROOT / "data" / "manifest.jsonl"
CHUNKS = PROJECT_ROOT / "data" / "chunks.jsonl"
CACHE = PROJECT_ROOT / "data" / "embeddings.npz"


def main() -> int:
    manifest = [json.loads(line) for line in MANIFEST.open()]
    chunks = [json.loads(line) for line in CHUNKS.open()]
    companies = {r["ticker"]: (str(r["cik"]), r["company"]) for r in manifest}

    cached: dict[str, np.ndarray] = {}
    if CACHE.exists():
        z = np.load(CACHE)
        cached = dict(zip(z["ids"].tolist(), z["vecs"], strict=True))
    todo = [c for c in chunks if c["id"] not in cached]
    if todo:
        t0 = time.perf_counter()
        vecs = Embedder().embed_passages(
            [index_text(companies[c["ticker"]][1], c["form"], c["section"], c["text"]) for c in todo])
        cached.update(zip([c["id"] for c in todo], vecs, strict=True))
        ids = list(cached)
        np.savez(CACHE, ids=np.array(ids), vecs=np.stack([cached[i] for i in ids]))
        print(f"embedded {len(todo):,} chunks in {time.perf_counter() - t0:.0f}s")

    conn = connect(autocommit=False)
    apply_schema(conn)
    with conn.transaction():
        company_id = {}
        for t, (cik, name) in companies.items():
            company_id[t] = conn.execute(
                "INSERT INTO graphrag.entities (type, name, cik, ticker) VALUES ('company', %s, %s, %s) "
                "ON CONFLICT (cik) WHERE cik IS NOT NULL DO UPDATE SET name = EXCLUDED.name, ticker = EXCLUDED.ticker "
                "RETURNING id", (name, cik, t)).fetchone()[0]
        for r in manifest:
            if r["kind"] in ("10-K", "DEF 14A"):
                conn.execute(
                    "INSERT INTO graphrag.filings (accession, form, filed, company_id) VALUES (%s, %s, %s, %s) "
                    "ON CONFLICT (accession) DO NOTHING", (r["accession"], r["form"], r["filed"], company_id[r["ticker"]]))
        with conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO graphrag.chunks (id, accession, section, start_char, end_char, text, embedding) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s) ON CONFLICT (id) DO UPDATE SET embedding = EXCLUDED.embedding",
                [(c["id"], c["accession"], c["section"], c["start_char"], c["end_char"], c["text"], cached[c["id"]])
                 for c in chunks])
    conn.execute("CREATE INDEX IF NOT EXISTS chunks_hnsw ON graphrag.chunks USING hnsw (embedding vector_cosine_ops)")
    conn.commit()
    n = conn.execute("SELECT count(*), count(embedding) FROM graphrag.chunks").fetchone()
    print(f"{len(company_id)} companies, {n[0]:,} chunks in Postgres ({n[1]:,} with embeddings), HNSW index built")
    return 0


if __name__ == "__main__":
    sys.exit(main())
