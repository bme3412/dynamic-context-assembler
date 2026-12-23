"""Handoff checks: run when a delta is merged into the case file. Each problem comes back as a message for the
agent that wrote it, saying what is wrong and how to fix it.

- quote_not_in_passage    a claim's quote isn't in its passage (verbatim, '...' may mark a cut)
- wrong_filing            the passage isn't from a filing of a company the claim names (an Exhibit 21 passage
                          for a subsidiary claim, the subject's 10-K for a competitor claim)
- unknown_passage         the passage id doesn't exist
- unknown_id              a computation, finding or verdict refers to an id the case file doesn't have
- stale_result            a computation's stored result differs from a fresh run of its query
- unsupported_finding     a finding names a company, or gives a count, that none of its sources contains
- constraint_broken       a task constraint doesn't hold (dataset companies only; no joint venture as a supply
                          link; only the task's jurisdictions)

None may fire on a gold case file; each must fire on a broken copy (tests/test_checks.py).
"""

from __future__ import annotations

import tempfile
from dataclasses import dataclass
from pathlib import Path

from . import db
from .labels import quote_in
from .state import VOCAB, CaseFile, Delta, NotFound

DATASET = set(VOCAB["tickers"])
OWNER = {"researcher": "researcher", "coder": "coder", "reviewer": "reviewer"}


@dataclass(frozen=True)
class Issue:
    check: str
    target: str
    agent: str                 # who should fix it
    message: str


def _name(x) -> str:
    return x.not_found if isinstance(x, NotFound) else str(x)


def check(case: CaseFile, delta: Delta, passages: dict[str, dict]) -> list[Issue]:
    """Problems with `delta`, judged against the case file it is about to join."""
    out: list[Issue] = []
    after = case.merge(delta)
    cons = {c.kind: c.values for c in case.task.constraints}

    for c in delta.claims:
        p = passages.get(c.passage_id)
        if p is None:
            out.append(Issue("unknown_passage", c.id, "researcher",
                             f"{c.id} cites passage {c.passage_id}, which doesn't exist. Cite the id `search` returned."))
            continue
        if not quote_in(p["text"], c.quote):
            out.append(Issue("quote_not_in_passage", c.id, "researcher",
                             f"{c.id}'s quote is not in passage {c.passage_id}. Copy the words exactly as they appear "
                             f"there (use '...' to cut), or cite the passage that holds them."))
        parties = {_name(c.subject), _name(c.object)}
        ok = {"supplier_of": p["form"] == "10-K" and p["ticker"] in parties,
              "competes_with": p["form"] == "10-K" and p["ticker"] == _name(c.subject),
              "subsidiary_in": p["form"] == "EX-21" and p["ticker"] == _name(c.subject)}[c.relation]
        if not ok:
            want = {"supplier_of": "the 10-K of the supplier or the customer",
                    "competes_with": f"the 10-K of {_name(c.subject)}, the company naming its competitor",
                    "subsidiary_in": f"the Exhibit 21 of {_name(c.subject)}"}[c.relation]
            out.append(Issue("wrong_filing", c.id, "researcher",
                             f"{c.id} cites {p['ticker']}'s {p['form']}; a {c.relation} claim must cite {want}."))
        if (c.relation == "supplier_of" and "exclude_joint_ventures" in cons
                and "joint venture" in p["text"].lower() and "joint venture" in c.quote.lower()):
            out.append(Issue("constraint_broken", c.id, "researcher",
                             f"{c.id} rests on a joint venture, and this task excludes joint ventures: a joint venture "
                             f"is not a supply link. Drop the claim unless the filing also states a purchase."))

    claim_ids = {c.id for c in after.claims}
    comp_ids = {c.id for c in after.computations}
    if delta.computations:
        with tempfile.TemporaryDirectory() as tmp:
            path = db.build(case if not delta.claims else after, Path(tmp) / "case.sqlite")
            for comp in delta.computations:
                missing = [i for i in comp.uses_claims if i not in claim_ids]
                if missing:
                    out.append(Issue("unknown_id", comp.id, "coder",
                                     f"{comp.id} uses claims {missing}, which aren't in the case file."))
                try:
                    fresh = db.query(path, comp.sql)
                except Exception as e:  # noqa: BLE001 - any query failure goes back to the coder
                    out.append(Issue("stale_result", comp.id, "coder", f"{comp.id}'s query fails: {e}. Fix the SQL."))
                    continue
                if fresh != comp.result:
                    out.append(Issue("stale_result", comp.id, "coder",
                                     f"{comp.id}'s stored result differs from running its query. Report what the "
                                     f"query returns."))

    sources = {c.id: c for c in after.claims} | {c.id: c for c in after.computations}
    for f in delta.findings:
        tag = f"finding {f.measure}" + (f" {f.subject}" if f.subject else "") + (f" {f.jurisdiction}" if f.jurisdiction else "")
        missing = [i for i in f.supported_by if i not in sources]
        if missing:
            out.append(Issue("unknown_id", tag, "reviewer", f"{tag} cites {missing}, which aren't in the case file."))
        values: set[str] = set()
        numbers: set[int] = set()
        for i in f.supported_by:
            s = sources.get(i)
            if s is None:
                continue
            if hasattr(s, "result"):
                for row in s.result:
                    values |= {str(v) for v in row.values()}
                    numbers |= {v for v in row.values() if isinstance(v, int)}
            else:
                values |= {_name(s.subject), _name(s.object)}
        loose = [c for c in f.companies if c not in values]
        if loose:
            out.append(Issue("unsupported_finding", tag, "reviewer",
                             f"{tag} names {loose}, which none of its sources contains. Cite the computation or "
                             f"claim that shows them, or drop them."))
        if f.count is not None and f.count not in numbers and f.count != len(f.companies):
            out.append(Issue("unsupported_finding", tag, "reviewer",
                             f"{tag} gives the count {f.count}, which none of its sources shows."))
        if "only_dataset" in cons and f.measure == "foundry_peers" and set(f.companies) - DATASET:
            out.append(Issue("constraint_broken", tag, "reviewer",
                             f"{tag} includes {sorted(set(f.companies) - DATASET)}, which are not dataset companies; "
                             f"this task asks only for the 26 dataset companies."))
        if "jurisdictions" in cons and f.jurisdiction and f.jurisdiction not in cons["jurisdictions"]:
            out.append(Issue("constraint_broken", tag, "reviewer",
                             f"{tag} is about {f.jurisdiction}; this task asks only about {cons['jurisdictions']}."))

    for v in delta.verdicts:
        if v.target not in claim_ids | comp_ids:
            out.append(Issue("unknown_id", v.target, "reviewer", f"A verdict targets {v.target}, which doesn't exist."))
    return out


def check_case(case: CaseFile, passages: dict[str, dict]) -> list[Issue]:
    """Replay a whole case file delta by delta, as the orchestrator would have merged it."""
    out, acc = [], CaseFile(task=case.task)
    for d in case.history:
        out += check(acc, d, passages)
        acc = acc.merge(d)
    return out
