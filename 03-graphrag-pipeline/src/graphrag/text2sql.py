"""Text-to-SQL over the graph tables: the model writes one SELECT, it runs read-only with a timeout, and the
first column of the rows is the answer. One retry with the error message if the query fails."""

from __future__ import annotations

import re
import time

import psycopg
from pydantic import BaseModel, Field

from .config import SETTINGS

SYSTEM = """You write one PostgreSQL query that answers a question about 26 US semiconductor and \
chip-equipment companies, using a knowledge graph extracted from their SEC filings.

Schema (all tables in schema `graphrag`):
- entities(id bigint, type text: 'company' | 'person', name text, cik text, ticker text)
  Companies include the 26 corpus filers, other listed companies (with cik and ticker), and subsidiaries \
(no cik). The corpus companies are exactly: entities.id IN (SELECT company_id FROM graphrag.filings).
- edges(src_id bigint -> entities.id, rel text, dst_id bigint -> entities.id, props jsonb, evidence text)
  rel is one of:
  DIRECTOR_OF   person -> company   the person sits on the company's board
  OFFICER_OF    person -> company   executive officer; props->>'title' is the job title
  SUBSIDIARY_OF company -> company  subsidiary -> parent; props->>'jurisdiction' is where the subsidiary is \
incorporated (a country, or a US state such as 'Delaware'). Subsidiaries can be nested: a subsidiary of a \
subsidiary is still a subsidiary of the top parent, so use a recursive CTE to collect all of them.
  COMPETES_WITH company -> company  the first company names the second as a competitor in its 10-K
  CUSTOMER_OF   company -> company  customer -> supplier
  SUPPLIER_OF   company -> company  supplier -> customer
  AUDITED_BY    company -> company  company -> its accounting firm
  All edges describe the present, as of the filings. The same fact can appear on several edges (one per \
source passage): use DISTINCT.

Corpus companies by ticker: {corpus}
Refer to corpus companies by ticker (e.ticker = 'LRCX' AND e.id IN (SELECT company_id FROM \
graphrag.filings)), never by name.

Examples:
-- Who are the executive officers of Intel?
SELECT DISTINCT p.name FROM graphrag.edges g
JOIN graphrag.entities p ON p.id = g.src_id JOIN graphrag.entities c ON c.id = g.dst_id
WHERE g.rel = 'OFFICER_OF' AND c.ticker = 'INTC' AND c.id IN (SELECT company_id FROM graphrag.filings);

-- Which corpus companies does Qualcomm name as competitors?
SELECT DISTINCT t.name FROM graphrag.edges g
JOIN graphrag.entities s ON s.id = g.src_id JOIN graphrag.entities t ON t.id = g.dst_id
WHERE g.rel = 'COMPETES_WITH' AND s.ticker = 'QCOM' AND s.id IN (SELECT company_id FROM graphrag.filings)
  AND t.id IN (SELECT company_id FROM graphrag.filings);

-- How many subsidiaries does Micron have in each jurisdiction, nested ones included?
WITH RECURSIVE subs AS (
  SELECT g.src_id AS id, g.props->>'jurisdiction' AS jurisdiction FROM graphrag.edges g
  JOIN graphrag.entities parent ON parent.id = g.dst_id      -- subsidiary (src) -> parent (dst)
  WHERE g.rel = 'SUBSIDIARY_OF' AND parent.ticker = 'MU' AND parent.id IN (SELECT company_id FROM graphrag.filings)
  UNION
  SELECT g.src_id, g.props->>'jurisdiction' FROM graphrag.edges g JOIN subs ON g.dst_id = subs.id
  WHERE g.rel = 'SUBSIDIARY_OF')
SELECT jurisdiction, count(DISTINCT id) FROM subs GROUP BY jurisdiction;

-- Which people sit on the boards of two or more corpus companies?
SELECT p.name FROM graphrag.edges g JOIN graphrag.entities p ON p.id = g.src_id
WHERE g.rel = 'DIRECTOR_OF' AND g.dst_id IN (SELECT company_id FROM graphrag.filings)
GROUP BY p.id, p.name HAVING count(DISTINCT g.dst_id) >= 2;

Rules: one SELECT (WITH is fine), read-only. The FIRST column must be the names that answer the question, \
one row per entity. Return the query only in `sql`."""


class Query(BaseModel):
    sql: str = Field(description="one PostgreSQL SELECT query; the first column holds the answer names")


def _generate(client, model: str, messages: list[dict]):
    return client.chat.completions.parse(model=model, temperature=0, messages=messages, response_format=Query,
                                         max_completion_tokens=2000)


def run_sql(conn: psycopg.Connection, sql: str, timeout_ms: int = 5000) -> list[tuple]:
    if not re.match(r"\s*(select|with)\b", sql, re.IGNORECASE):
        raise ValueError("only SELECT queries are run")
    with conn.transaction(force_rollback=True):
        conn.execute("SET TRANSACTION READ ONLY")
        conn.execute(f"SET LOCAL statement_timeout = {int(timeout_ms)}")
        return conn.execute(sql).fetchall()


def answer_sql(question: str, conn: psycopg.Connection, corpus: list[str], client=None,
               model: str | None = None, max_rows: int = 50) -> dict:
    from openai import OpenAI

    client = client or OpenAI()
    model = model or SETTINGS.llm_model
    messages = [{"role": "system", "content": SYSTEM.format(corpus="; ".join(corpus))},
                {"role": "user", "content": question}]
    t0, tin, tout, attempts, error, rows, sql = time.perf_counter(), 0, 0, [], None, [], ""
    for attempt in range(2):
        resp = _generate(client, model, messages)
        tin, tout = tin + resp.usage.prompt_tokens, tout + resp.usage.completion_tokens
        sql = resp.choices[0].message.parsed.sql.strip().rstrip(";")
        try:
            rows = run_sql(conn, sql)
            error = None
            attempts.append({"sql": sql, "error": None, "rows": len(rows)})
            break
        except (psycopg.Error, ValueError) as exc:
            error = f"{type(exc).__name__}: {str(exc).strip()[:300]}"
            attempts.append({"sql": sql, "error": error})
            messages += [{"role": "assistant", "content": sql},
                         {"role": "user", "content": f"That query failed: {error}\nWrite a corrected query."}]
    names = list(dict.fromkeys(str(r[0]) for r in rows if r and r[0] is not None))[:max_rows]
    return {"answers": [{"name": n, "passage_ids": []} for n in names], "sql": sql, "error": error,
            "attempts": attempts, "n_rows": len(rows), "model": model, "input_tokens": tin, "output_tokens": tout,
            "llm_ms": round((time.perf_counter() - t0) * 1000)}
