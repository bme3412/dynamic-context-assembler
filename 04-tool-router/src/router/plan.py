"""The typed query plan: what the model emits instead of SQL.

A plan starts from one company (or all 26 in the dataset) and applies steps in order to a set of companies:
- hop: replace the set with its suppliers, customers or named competitors (optionally one supply kind, optionally
  only companies in the dataset);
- filter: keep members with a subsidiary in a jurisdiction, or that buy from a given supplier;
- intersect: keep members that are also in another plan's result.

Every argument is a closed vocabulary frozen in vocab.json, so a misspelt company, an invented kind or an
unknown country cannot be expressed. Fields have no defaults: strict structured outputs require every field, and a
gold plan spells out every choice.
"""

from __future__ import annotations

import json
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .config import VOCAB_FILE

VOCAB = json.loads(VOCAB_FILE.read_text())
ALL = "ALL_DATASET_COMPANIES"

CompanyId = Literal[tuple(VOCAB["companies"])]              # type: ignore[valid-type]
Jurisdiction = Literal[tuple(VOCAB["jurisdictions"])]       # type: ignore[valid-type]
SupplyKind = Literal[tuple(VOCAB["supply_kinds"])]          # type: ignore[valid-type]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Hop(_Strict):
    """Replace the set with the companies one link away."""
    op: Literal["hop"]
    rel: Literal["suppliers", "customers", "competitors"] = Field(
        description="suppliers: who sells to each member; customers: who each member sells to; "
                    "competitors: who each member names as a competitor in its 10-K")
    kind: SupplyKind | None = Field(description="Only supply links of this kind (suppliers/customers only)")
    only_dataset: bool = Field(description="Keep only the 26 companies whose filings are in the dataset")

    @model_validator(mode="after")
    def _kind_needs_supply(self) -> Hop:
        if self.kind is not None and self.rel == "competitors":
            raise ValueError("kind applies to supply links, not to competitors")
        return self


class Filter(_Strict):
    """Keep members that meet one condition."""
    op: Literal["filter"]
    has_subsidiary_in: Jurisdiction | None = Field(description="Has a subsidiary (Exhibit 21) in this jurisdiction")
    uses_supplier: CompanyId | None = Field(description="Buys from this supplier")

    @model_validator(mode="after")
    def _exactly_one(self) -> Filter:
        if (self.has_subsidiary_in is None) == (self.uses_supplier is None):
            raise ValueError("a filter sets exactly one of has_subsidiary_in and uses_supplier")
        return self


class Intersect(_Strict):
    """Keep members that are also in another plan's result."""
    op: Literal["intersect"]
    other: Plan


Step = Annotated[Hop | Filter | Intersect, Field(discriminator="op")]


class Plan(_Strict):
    start: CompanyId | Literal["ALL_DATASET_COMPANIES"] = Field(  # type: ignore[valid-type]
        description="One company, or ALL_DATASET_COMPANIES for the 26 companies whose filings are in the dataset")
    steps: list[Step]


Intersect.model_rebuild()


# Short constructors, for gold plans and tests.
def hop(rel: str, kind: str | None = None, only_dataset: bool = False) -> Hop:
    return Hop(op="hop", rel=rel, kind=kind, only_dataset=only_dataset)


def where(has_subsidiary_in: str | None = None, uses_supplier: str | None = None) -> Filter:
    return Filter(op="filter", has_subsidiary_in=has_subsidiary_in, uses_supplier=uses_supplier)


def both(other: Plan) -> Intersect:
    return Intersect(op="intersect", other=other)


def plan(start: str, *steps: Hop | Filter | Intersect) -> Plan:
    return Plan(start=start, steps=list(steps))
