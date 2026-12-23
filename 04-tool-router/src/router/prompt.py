"""The one prompt every level gets. Levels differ only in how the output is enforced, never in what the model is told.

The plan format is described in prose with three worked examples, written as JSON. The examples are chosen not
to repeat any question in either set (no example uses a company and parameter pair from eval/), though they share
plan shapes with some question types, as 03's text-to-SQL examples did.
"""

from __future__ import annotations

import json

from .entities import DATASET, ENTITIES
from .plan import ALL, VOCAB, both, hop, plan, where

EXAMPLES = [
    ("Which memory suppliers does Wolfspeed name in its 10-K?",
     plan("WOLF", hop("suppliers", kind="memory"))),
    ("Which of the companies Intel names as competitors in its 10-K buy from Samsung?",
     plan("INTC", hop("competitors"), where(uses_supplier="Samsung Electronics"))),
    ("Which companies in the dataset buy from both TSMC and UMC?",
     plan("TSMC", hop("customers", only_dataset=True), both(plan("UMC", hop("customers", only_dataset=True))))),
]


def _company_lines() -> str:
    out = []
    for k in VOCAB["companies"]:
        name, aliases = ENTITIES[k]
        extra = f" (also: {', '.join(aliases)})" if aliases else ""
        out.append(f"- {k}: {name}{extra}{' [dataset]' if k in DATASET else ''}")
    return "\n".join(out)


SYSTEM = f"""You turn a question about the supply chains and subsidiaries of 26 US semiconductor and \
chip-equipment companies into a query plan. The plan runs on a knowledge graph extracted from their 10-K filings. \
You do not answer the question: you write the plan, and the plan is executed.

The graph holds three kinds of fact:
- supply links: supplier -> customer, each with a kind: {", ".join(VOCAB["supply_kinds"])}. A link with no kind \
(or found because the supplier named its customer) still counts when no kind is asked for.
- competitors: company A names company B as a competitor in A's 10-K (both among the 26).
- subsidiaries: a company has a subsidiary incorporated in a jurisdiction (Exhibit 21, nested ones included).

A plan is a JSON object {{"start": ..., "steps": [...]}}. It starts from a set of companies and applies each step \
to the current set, in order. Each step works on the result of the step before it.
- "start": one company id from the list below, or "{ALL}" for all 26 dataset companies.
- {{"op": "suppliers", "kind": <kind or null>, "only_dataset": true|false}}: replace the set with the companies \
that sell to its members.
- {{"op": "customers", "kind": <kind or null>, "only_dataset": true|false}}: replace the set with the companies \
its members sell to.
- {{"op": "competitors"}}: replace the set with the companies its members name as competitors.
- {{"op": "has_subsidiary_in", "jurisdiction": <jurisdiction>}}: keep members with a subsidiary there.
- {{"op": "uses_supplier", "supplier": <company id>}}: keep members that buy from that supplier.
- {{"op": "intersect", "other": <a plan>}}: keep members that are also in the other plan's result.
"kind" keeps only supply links of that kind. A question about suppliers or customers in general, or one that \
lists several kinds of supplier, means every kind: kind null, in one step. Set a kind only when the question \
asks for exactly one ("foundries": "foundry"). "only_dataset": true keeps only the 26 dataset companies ("companies \
in the dataset", "in the corpus"). Every field must be present.

Company ids (use the id, never a name):
{_company_lines()}

Jurisdictions: {"; ".join(VOCAB["jurisdictions"])}

Examples:
""" + "\n".join(f"Q: {q}\n{p.model_dump_json()}" for q, p in EXAMPLES) + """

Return only the plan, as one JSON object."""


def messages(question: str) -> list[dict]:
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": question}]


def check_examples_are_not_questions(questions: list[dict]) -> None:
    texts = {q["question"] for q in questions}
    assert not texts & {q for q, _ in EXAMPLES}, "an example repeats a question"
    json.dumps(SYSTEM)
