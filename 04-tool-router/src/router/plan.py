"""The typed query plan: what the model emits instead of SQL.

A plan starts from one company (or all 26 in the dataset) and applies steps in order to a set of companies:
- suppliers / customers: replace the set with its members' suppliers or customers (optionally one supply kind,
  optionally only companies in the dataset);
- competitors: replace the set with the companies its members name as competitors;
- has_subsidiary_in / uses_supplier: keep members with a subsidiary in a jurisdiction, or that buy from a supplier;
- intersect: keep members that are also in another plan's result.

Every argument is a closed vocabulary frozen in vocab.json, so a misspelt company, an invented kind or an
unknown country cannot be expressed. Fields have no defaults: strict structured outputs require every field, and a
gold plan spells out every choice.

Schema v2. Every rule lives in the JSON Schema itself, none in Python validators, so the API's constrained
decoding enforces all of them. v1 had a generic `hop` (rel + kind) and a two-field `filter` with "set exactly one"
and "no kind on competitors" checked in Python; strict mode cannot carry such rules and let 2 of 31 plans through
that broke them (results/ladder/v1).
"""

from __future__ import annotations

import json
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from .config import VOCAB_FILE

VOCAB = json.loads(VOCAB_FILE.read_text())
ALL = "ALL_DATASET_COMPANIES"

CompanyId = Literal[tuple(VOCAB["companies"])]              # type: ignore[valid-type]
Jurisdiction = Literal[tuple(VOCAB["jurisdictions"])]       # type: ignore[valid-type]
SupplyKind = Literal[tuple(VOCAB["supply_kinds"])]          # type: ignore[valid-type]

KIND = "Only supply links of this kind; null for every kind"
ONLY = "Keep only the 26 companies whose filings are in the dataset"


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Suppliers(_Strict):
    """Replace the set with the companies that sell to its members."""
    op: Literal["suppliers"]
    kind: SupplyKind | None = Field(description=KIND)
    only_dataset: bool = Field(description=ONLY)


class Customers(_Strict):
    """Replace the set with the companies its members sell to."""
    op: Literal["customers"]
    kind: SupplyKind | None = Field(description=KIND)
    only_dataset: bool = Field(description=ONLY)


class Competitors(_Strict):
    """Replace the set with the companies its members name as competitors in their 10-Ks."""
    op: Literal["competitors"]


class HasSubsidiaryIn(_Strict):
    """Keep members with a subsidiary (Exhibit 21, nested ones included) in this jurisdiction."""
    op: Literal["has_subsidiary_in"]
    jurisdiction: Jurisdiction


class UsesSupplier(_Strict):
    """Keep members that buy from this supplier."""
    op: Literal["uses_supplier"]
    supplier: CompanyId


class Intersect(_Strict):
    """Keep members that are also in another plan's result."""
    op: Literal["intersect"]
    other: Plan


Step = Annotated[Suppliers | Customers | Competitors | HasSubsidiaryIn | UsesSupplier | Intersect,
                 Field(discriminator="op")]
Hop = Suppliers | Customers | Competitors
Filter = HasSubsidiaryIn | UsesSupplier


class Plan(_Strict):
    start: CompanyId | Literal["ALL_DATASET_COMPANIES"] = Field(  # type: ignore[valid-type]
        description="One company, or ALL_DATASET_COMPANIES for the 26 companies whose filings are in the dataset")
    steps: list[Step]


Intersect.model_rebuild()


# Short constructors, for gold plans and tests.
def hop(rel: str, kind: str | None = None, only_dataset: bool = False) -> Hop:
    if rel == "competitors":
        if kind is not None or only_dataset:
            raise ValueError("competitors take no kind and are always dataset companies")
        return Competitors(op="competitors")
    cls = {"suppliers": Suppliers, "customers": Customers}[rel]
    return cls(op=rel, kind=kind, only_dataset=only_dataset)


def where(has_subsidiary_in: str | None = None, uses_supplier: str | None = None) -> Filter:
    if (has_subsidiary_in is None) == (uses_supplier is None):
        raise ValueError("set exactly one condition")
    if has_subsidiary_in is not None:
        return HasSubsidiaryIn(op="has_subsidiary_in", jurisdiction=has_subsidiary_in)
    return UsesSupplier(op="uses_supplier", supplier=uses_supplier)


def both(other: Plan) -> Intersect:
    return Intersect(op="intersect", other=other)


def plan(start: str, *steps) -> Plan:
    return Plan(start=start, steps=list(steps))
