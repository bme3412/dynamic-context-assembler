"""Text-to-SQL over the graph tables: the model writes one SELECT, it runs read-only with a timeout, and the
first column of the rows is the answer. Any further columns (a count, a jurisdiction, the other company in a
pair) are kept and shown beside it. One retry with the error message if the query fails."""

from __future__ import annotations

import re
import time
from decimal import Decimal

import psycopg
from openai import LengthFinishReasonError
from pydantic import BaseModel, Field

from . import claude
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
  SUPPLIER_OF   company -> company  supplier -> customer. Every supply link is stored this way, also when \
the filing named a customer; there is no CUSTOMER_OF edge. props->>'kind' says what the link is: 'foundry', \
'memory', 'assembly_test', 'contract_manufacturer', 'equipment', 'materials' or 'components' (what the supplier \
provides), or 'customer' / 'distributor' (the supplier's filing names this customer or distributor); NULL on a \
few links. A question about suppliers or customers in general means every kind: filter on kind only when the \
question asks for one ("foundries": kind = 'foundry'). Never filter company names on words like 'foundry'.
  AUDITED_BY    company -> company  company -> its accounting firm
  All edges describe the present, as of the filings. The same fact can appear on several edges (one per \
source passage): use DISTINCT.
- Two views, easier than edges for their questions:
  supply(supplier_id, customer_id, kind): every SUPPLIER_OF link, named by role, so its direction can't be \
misread.
  subsidiaries(parent_id, subsidiary_id, jurisdiction): every subsidiary of every company, nested ones \
included, so no recursive query is needed.
- aliases(entity_id bigint -> entities.id, alias text): every spelling the filings use for an entity. \
entities.name is the legal name from EDGAR ('TAIWAN SEMICONDUCTOR MANUFACTURING CO LTD'), which the question \
rarely uses, so find a company outside the corpus through its aliases: \
EXISTS (SELECT 1 FROM graphrag.aliases a WHERE a.entity_id = e.id AND a.alias ILIKE '%samsung%').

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
SELECT s.jurisdiction, count(DISTINCT s.subsidiary_id) AS subsidiaries FROM graphrag.subsidiaries s
JOIN graphrag.entities parent ON parent.id = s.parent_id
WHERE parent.ticker = 'MU' AND parent.id IN (SELECT company_id FROM graphrag.filings)
GROUP BY s.jurisdiction;

-- Which corpus companies buy from Samsung?
SELECT DISTINCT c.ticker FROM graphrag.supply sp
JOIN graphrag.entities c ON c.id = sp.customer_id
WHERE c.id IN (SELECT company_id FROM graphrag.filings)
  AND EXISTS (SELECT 1 FROM graphrag.aliases a WHERE a.entity_id = sp.supplier_id AND a.alias ILIKE '%samsung%');

-- Which people sit on the boards of two or more corpus companies?
SELECT p.name FROM graphrag.edges g JOIN graphrag.entities p ON p.id = g.src_id
WHERE g.rel = 'DIRECTOR_OF' AND g.dst_id IN (SELECT company_id FROM graphrag.filings)
GROUP BY p.id, p.name HAVING count(DISTINCT g.dst_id) >= 2;

Rules: one SELECT (WITH is fine), read-only. The FIRST column must be the names that answer the question, \
one row per answer. Add more columns, with clear aliases, when the question asks for more than names: a count, a \
jurisdiction, a title, or the other company in a pair. Return the query only in `sql`."""


class Query(BaseModel):
    sql: str = Field(description="one PostgreSQL SELECT query; the first column holds the answer names, any "
                               "further columns the details the question asks for")


def _generate(client, model: str, messages: list[dict]):
    return client.chat.completions.parse(model=model, temperature=0, messages=messages, response_format=Query,
                                         max_completion_tokens=2000)


def run_sql(conn: psycopg.Connection, sql: str, timeout_ms: int = 5000) -> tuple[list[str], list[tuple]]:
    """The column names and the rows."""
    if not re.match(r"\s*(select|with)\b", sql, re.IGNORECASE):
        raise ValueError("only SELECT queries are run")
    with conn.transaction(force_rollback=True):
        conn.execute("SET TRANSACTION READ ONLY")
        conn.execute(f"SET LOCAL statement_timeout = {int(timeout_ms)}")
        cur = conn.execute(sql)
        return [d.name for d in cur.description or []], cur.fetchall()


def _cell(v):
    """A JSON-safe cell: numbers stay numbers (Decimal from count/avg becomes int or float), the rest is text."""
    if v is None or isinstance(v, (bool, int, float)):
        return v
    if isinstance(v, Decimal):
        return int(v) if v == v.to_integral_value() else float(v)
    return str(v)


def answer_sql(question: str, conn: psycopg.Connection, corpus: list[str], client=None,
               model: str | None = None, max_rows: int = 50) -> dict:
    model = model or SETTINGS.llm_model
    if not claude.is_claude(model):
        from openai import OpenAI

        client = client or OpenAI()
    messages = [{"role": "system", "content": SYSTEM.format(corpus="; ".join(corpus))},
                {"role": "user", "content": question}]
    t0, tin, tout, attempts, error, rows, columns, sql = time.perf_counter(), 0, 0, [], None, [], [], ""
    for attempt in range(2):
        try:
            if claude.is_claude(model):
                out, stop, i, o = claude.parse(client, model, messages, Query)
                tin, tout = tin + i, tout + o
                if out is None:
                    error = stop
                    attempts.append({"sql": "", "error": error})
                    continue
                query = out.sql
            else:
                resp = _generate(client, model, messages)
                tin, tout = tin + resp.usage.prompt_tokens, tout + resp.usage.completion_tokens
                query = resp.choices[0].message.parsed.sql
        except LengthFinishReasonError as exc:
            # The model ran on past the output limit (seen once, writing a query that never ended): a failed
            # attempt like a query error, not a crash of the whole run.
            tin, tout = tin + exc.completion.usage.prompt_tokens, tout + exc.completion.usage.completion_tokens
            error = "LengthFinishReasonError: the query was cut off at the output limit"
            attempts.append({"sql": "", "error": error})
            messages += [{"role": "user", "content": "Your last query was cut off at the length limit. Write a "
                                                     "shorter one."}]
            continue
        sql = query.strip().rstrip(";")
        try:
            columns, rows = run_sql(conn, sql)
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
            "attempts": attempts, "n_rows": len(rows), "columns": columns,
            "rows": [[_cell(v) for v in r] for r in rows[:max_rows]], "model": model, "input_tokens": tin, "output_tokens": tout,
            "llm_ms": round((time.perf_counter() - t0) * 1000)}
