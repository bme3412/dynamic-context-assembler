"""The Coder's database: a case file's claims as SQLite tables, queried read-only.

    claims(id, relation, subject, object, kind, subsidiary, passage_id)
    companies(id, in_dataset)                       -- every company id, 1 for the 26 in the dataset

A NotFound name is stored as '?' + the name, so it can't join with a real id. Phase 3 moves query execution into a
separate process with no network; here it runs in-process with a time limit.
"""

from __future__ import annotations

import re
import sqlite3
import time
from pathlib import Path

from .state import VOCAB, CaseFile, NotFound

SELECT = re.compile(r"^\s*(select|with)\b", re.IGNORECASE)


def _id(x) -> str | None:
    return None if x is None else ("?" + x.not_found if isinstance(x, NotFound) else x)


def build(case: CaseFile, path: Path) -> Path:
    path.unlink(missing_ok=True)
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE claims (id TEXT PRIMARY KEY, relation TEXT, subject TEXT, object TEXT, kind TEXT, "
                "subsidiary TEXT, passage_id TEXT)")
    con.execute("CREATE TABLE companies (id TEXT PRIMARY KEY, in_dataset INTEGER)")
    con.executemany("INSERT INTO claims VALUES (?,?,?,?,?,?,?)",
                    [(c.id, c.relation, _id(c.subject), _id(c.object), c.kind, c.subsidiary, c.passage_id)
                     for c in case.claims])
    tickers = set(VOCAB["tickers"])
    con.executemany("INSERT INTO companies VALUES (?,?)", [(c, int(c in tickers)) for c in VOCAB["companies"]])
    con.commit()
    con.close()
    return path


def query(path: Path, sql: str, timeout_s: float = 5.0, max_rows: int = 500) -> list[dict]:
    if not SELECT.match(sql):
        raise ValueError("only one SELECT (or WITH ... SELECT) query is allowed")
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    deadline = time.monotonic() + timeout_s
    con.set_progress_handler(lambda: int(time.monotonic() > deadline), 10_000)
    try:
        cur = con.execute(sql)
        cols = [d[0] for d in cur.description or []]
        return [dict(zip(cols, row, strict=True)) for row in cur.fetchmany(max_rows)]
    finally:
        con.close()
