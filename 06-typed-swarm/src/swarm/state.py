"""The typed state the agents share: a CaseFile built from deltas.

Agents never edit the case file. Each returns a Delta; the orchestrator validates it, checks it and appends it.
Nothing is overwritten: a fix is a new item that `supersedes` the old one, so the state after every hop is kept and
drift can be scored per hop.

Every field that names something takes a value from a closed list (vocab.json) or NotFound: a closed list with no
honest way out swaps an unknown name for the nearest known one.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

VOCAB = json.loads((Path(__file__).parent / "vocab.json").read_text())
CompanyId = Literal[tuple(VOCAB["companies"])]          # type: ignore[valid-type]
Ticker = Literal[tuple(VOCAB["tickers"])]               # type: ignore[valid-type]
Jurisdiction = Literal[tuple(VOCAB["jurisdictions"])]   # type: ignore[valid-type]
SupplyKind = Literal[tuple(VOCAB["supply_kinds"])]      # type: ignore[valid-type]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class NotFound(Strict):
    not_found: str = Field(description="The name as the filing gives it, when it is not on the list")


class Constraint(Strict):
    kind: Literal["only_dataset", "exclude_joint_ventures", "kinds", "jurisdictions"]
    values: list[str] = Field(description="Supply kinds or jurisdictions, for kinds and jurisdictions; else empty")


class Task(Strict):
    id: str
    split: Literal["dev", "heldout"]
    brief: Literal["dependence", "shared_suppliers", "rival_geography"]
    companies: list[Ticker]
    question: str
    constraints: list[Constraint]


class Claim(Strict):
    id: str
    relation: Literal["supplier_of", "competes_with", "subsidiary_in"]
    subject: CompanyId | NotFound
    object: CompanyId | Jurisdiction | NotFound
    kind: SupplyKind | None = Field(description="supplier_of only: what the supplier provides")
    subsidiary: str | None = Field(description="subsidiary_in only: the subsidiary's name")
    passage_id: str
    quote: str = Field(description="Words from the passage, verbatim; '...' may mark a cut")
    supersedes: str | None

    @model_validator(mode="after")
    def _fields_fit_relation(self) -> Claim:
        if self.relation != "supplier_of" and self.kind is not None:
            raise ValueError("kind is for supplier_of claims")
        if (self.relation == "subsidiary_in") != (self.subsidiary is not None):
            raise ValueError("subsidiary is set exactly on subsidiary_in claims")
        return self


class Computation(Strict):
    id: str
    purpose: str
    sql: str
    uses_claims: list[str]
    result: list[dict] = Field(description="Filled by running the query, never by the model")
    supersedes: str | None


class Verdict(Strict):
    target: str
    status: Literal["ok", "wrong", "unsupported"]
    reason: str
    fix: str | None


class Finding(Strict):
    measure: Literal["suppliers", "foundry_peers", "shared_suppliers", "rivals_with_subsidiaries",
                     "subsidiary_count"]
    subject: CompanyId | None = Field(description="subsidiary_count: the competitor counted")
    jurisdiction: Jurisdiction | None
    statement: str
    companies: list[CompanyId]
    count: int | None
    supported_by: list[str] = Field(min_length=1)

    def key(self) -> tuple:
        return (self.measure, self.subject, self.jurisdiction)


class Delta(Strict):
    agent: Literal["researcher", "coder", "reviewer", "orchestrator"]
    round: int
    claims: list[Claim] = []
    computations: list[Computation] = []
    verdicts: list[Verdict] = []
    findings: list[Finding] = []


class CaseFile(Strict):
    task: Task
    history: list[Delta] = []

    def _live(self, items: list) -> list:
        gone = {x.supersedes for x in items if x.supersedes}
        return [x for x in items if x.id not in gone]

    @property
    def claims(self) -> list[Claim]:
        return self._live([c for d in self.history for c in d.claims])

    @property
    def computations(self) -> list[Computation]:
        return self._live([c for d in self.history for c in d.computations])

    @property
    def verdicts(self) -> list[Verdict]:
        return [v for d in self.history for v in d.verdicts]

    @property
    def findings(self) -> list[Finding]:
        """The latest delta with findings replaces earlier findings: the brief is rewritten, not appended to."""
        for d in reversed(self.history):
            if d.findings:
                return list(d.findings)
        return []

    def merge(self, delta: Delta) -> CaseFile:
        ids = {x.id for d in self.history for x in [*d.claims, *d.computations]}
        new = [x.id for x in [*delta.claims, *delta.computations]]
        if len(set(new)) != len(new) or ids & set(new):
            raise ValueError(f"ids must be new and unique: {sorted(ids & set(new)) or new}")
        for x in [*delta.claims, *delta.computations]:
            if x.supersedes and x.supersedes not in ids:
                raise ValueError(f"{x.id} supersedes {x.supersedes}, which does not exist")
        return self.model_copy(update={"history": [*self.history, delta]})
