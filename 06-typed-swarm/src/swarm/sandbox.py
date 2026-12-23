"""Run the Coder's SQL in a separate process: read-only SQLite, one SELECT, a hard time limit.

The worker is this module run as a script; it reads the query on stdin and prints the rows as JSON. A query that
hangs or crashes takes only the worker down.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


class QueryError(Exception):
    pass


def run_query(path: Path, sql: str, timeout_s: float = 10.0) -> list[dict]:
    try:
        p = subprocess.run([sys.executable, "-I", __file__, str(path)], input=sql, capture_output=True, text=True, check=False,
                           timeout=timeout_s)
    except subprocess.TimeoutExpired as e:
        raise QueryError(f"the query ran longer than {timeout_s:.0f} s") from e
    out = json.loads(p.stdout or "{}")
    if "error" in out:
        raise QueryError(out["error"])
    return out["rows"]


def _worker(path: str) -> None:
    import re
    import sqlite3
    sql = sys.stdin.read()
    try:
        if not re.match(r"^\s*(select|with)\b", sql, re.IGNORECASE):
            raise ValueError("only one SELECT (or WITH ... SELECT) query is allowed")
        con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        cur = con.execute(sql)
        cols = [d[0] for d in cur.description or []]
        rows = [dict(zip(cols, r, strict=True)) for r in cur.fetchmany(500)]
        print(json.dumps({"rows": rows}))
    except Exception as e:  # noqa: BLE001 - reported to the caller as the query's error
        print(json.dumps({"error": f"{type(e).__name__}: {e}"}))


if __name__ == "__main__":
    _worker(sys.argv[1])
