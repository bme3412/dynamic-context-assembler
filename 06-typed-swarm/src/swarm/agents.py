"""The three agents of the typed arm, and the tools they use.

Each agent returns a draft (no ids, no query results); the orchestrator numbers the drafts, fills in results by
running the queries, and builds the Delta.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from . import sandbox
from .llm import Tool, Turn, run_turn
from .prompts import ROLE, TYPED, task_text
from .search import Search
from .state import VOCAB, CaseFile, CompanyId, Finding, Jurisdiction, NotFound, SupplyKind, Verdict


class _S(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SupplyDraft(_S):
    relation: Literal["supplier_of"]
    subject: CompanyId | NotFound                                   # type: ignore[valid-type]
    object: CompanyId | NotFound                                    # type: ignore[valid-type]
    kind: SupplyKind | None                                         # type: ignore[valid-type]
    passage_id: str
    quote: str
    supersedes: str | None


class CompetitorDraft(_S):
    relation: Literal["competes_with"]
    subject: CompanyId | NotFound                                   # type: ignore[valid-type]
    object: CompanyId | NotFound                                    # type: ignore[valid-type]
    passage_id: str
    quote: str
    supersedes: str | None


class SubsidiaryDraft(_S):
    relation: Literal["subsidiary_in"]
    subject: CompanyId | NotFound                                   # type: ignore[valid-type]
    object: Jurisdiction | NotFound                                 # type: ignore[valid-type]
    subsidiary: str
    passage_id: str
    quote: str
    supersedes: str | None


ClaimDraft = SupplyDraft | CompetitorDraft | SubsidiaryDraft


class ResearcherOut(_S):
    claims: list[ClaimDraft]                                        # type: ignore[valid-type]


class ComputationDraft(_S):
    purpose: str
    sql: str
    uses_claims: list[str]
    supersedes: str | None


class CoderOut(_S):
    computations: list[ComputationDraft]


class ReviewerOut(_S):
    verdicts: list[Verdict]
    findings: list[Finding] = Field(description="The brief: every finding the task asks for")


TICKERS = set(VOCAB["tickers"])


def search_tools(s: Search) -> list[Tool]:
    """search and read, for one agent turn. A passage already returned in this turn is not returned again, so a
    repeated search moves on to the next results (a way to page through them) instead of showing the same ones."""
    seen: set[str] = set()

    def search(query: str, company: str | None, form: str | None, item: str | None) -> list[dict] | dict:
        if company is not None and company not in TICKERS:
            return {"error": f"company must be one of the 26 tickers ({', '.join(sorted(TICKERS))}) or null; "
                             f"to find mentions of another company, put its name in the query"}
        if form not in (None, "10-K", "EX-21"):
            return {"error": "form must be '10-K', 'EX-21' or null"}
        hits = [h for h in s.search(query, company=company, form=form, item=item, k=40) if h["id"] not in seen][:6]
        if not hits:
            return {"error": "no new passages for this search; try other words or filters"}
        seen.update(h["id"] for h in hits)
        return [{"passage_id": h["id"], "company": h["ticker"], "form": h["form"], "item": h["item"],
                 "text": h["text"]} for h in hits]

    def read(passage_id: str) -> dict:
        p = s.read(passage_id)
        return {"error": "no such passage"} if p is None else {
            "passage_id": p["id"], "company": p["ticker"], "form": p["form"], "item": p["item"], "text": p["text"]}

    nullable = {"type": ["string", "null"]}
    return [
        Tool("search", "Search the filings' passages (BM25). Filters are optional: pass null to skip one.",
             {"type": "object", "additionalProperties": False, "required": ["query", "company", "form", "item"],
              "properties": {"query": {"type": "string"}, "company": {**nullable, "description": "a ticker"},
                             "form": {**nullable, "description": "'10-K' or 'EX-21'"},
                             "item": {**nullable, "description": "10-K Item, e.g. '1' or '1A'"}}}, search),
        Tool("read", "Read one passage in full.",
             {"type": "object", "additionalProperties": False, "required": ["passage_id"],
              "properties": {"passage_id": {"type": "string"}}}, read),
    ]


def sql_tool(path: Path) -> Tool:
    def sql(query: str) -> dict:
        try:
            return {"rows": sandbox.run_query(path, query)[:50]}
        except sandbox.QueryError as e:
            return {"error": str(e)}
    return Tool("sql", "Run one read-only SELECT over the claims and companies tables; returns up to 50 rows.",
                {"type": "object", "additionalProperties": False, "required": ["query"],
                 "properties": {"query": {"type": "string"}}}, sql)


def state_json(case: CaseFile, parts: tuple[str, ...]) -> str:
    out = {}
    if "claims" in parts:
        out["claims"] = [c.model_dump(mode="json", exclude={"supersedes"}) for c in case.claims]
    if "computations" in parts:
        out["computations"] = [c.model_dump(mode="json", exclude={"supersedes"}) for c in case.computations]
    if "verdicts" in parts:
        out["verdicts"] = [v.model_dump(mode="json") for v in case.verdicts]
    return json.dumps(out)


ROUNDS = {"researcher": 16, "coder": 6, "reviewer": 8}            # tool-call rounds per turn


def ask(role: str, case: CaseFile, tools: list[Tool], output: type[BaseModel], extra: str = "",
        parts: tuple[str, ...] = ()) -> Turn:
    user = task_text(case.task)
    if parts:
        user += "\n\nCase file so far:\n" + state_json(case, parts)
    if extra:
        user += "\n\n" + extra
    msgs = [{"role": "system", "content": ROLE[role] + "\n\n" + TYPED[role]}, {"role": "user", "content": user}]
    return run_turn(msgs, tools, output, max_rounds=ROUNDS[role])
