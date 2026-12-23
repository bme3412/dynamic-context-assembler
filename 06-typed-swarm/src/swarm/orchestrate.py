"""The typed arm: Researcher -> Coder -> Reviewer over one CaseFile, with handoff checks and fix rounds.

Each hop: the agent returns a draft; the orchestrator numbers it, runs the Coder's queries, builds the Delta and
runs the handoff checks. Problems go back to the same agent with the checks' messages, at most twice; then the
delta is merged whatever its state, and its remaining problems are logged. After the Reviewer, verdicts that are
not 'ok' send work back (claims to the Researcher, computations to the Coder), at most twice, and the Reviewer
reviews again. Nothing is ever overwritten: every hop's delta stays in the case file's history.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

from pydantic import TypeAdapter, ValidationError

from . import db, sandbox
from .agents import (
    ClaimDraft,
    CoderOut,
    ComputationDraft,
    ResearcherOut,
    ReviewerOut,
    ask,
    search_tools,
    sql_tool,
)
from .checks import Issue, check
from .llm import first_json, salvage_items
from .search import Search
from .state import CaseFile, Claim, Computation, Delta, Task

MAX_CHECK_RETRIES = 2
MAX_FIX_ROUNDS = 2


class Run:
    def __init__(self, task: Task, search: Search, workdir: Path):
        self.case, self.search, self.workdir = CaseFile(task=task), search, workdir
        self.log: list[dict] = []
        self.n_claims = self.n_comps = 0

    # -- turning drafts into deltas ---------------------------------------------------------------
    def _claims(self, out: ResearcherOut, rnd: int) -> Delta:
        claims = []
        merged = {c.id for c in self.case.claims}
        for d in out.claims:
            if d.supersedes not in merged:        # a retry may point at a claim that was never merged
                d = d.model_copy(update={"supersedes": None})
            self.n_claims += 1
            fields = {"kind": None, "subsidiary": None, **d.model_dump()}
            claims.append(Claim(id=f"c{self.n_claims}", **fields))
        return Delta(agent="researcher", round=rnd, claims=claims)

    def _comps(self, out: CoderOut, rnd: int, path: Path) -> Delta:
        comps = []
        merged = {c.id for c in self.case.computations}
        for d in out.computations:
            if d.supersedes not in merged:
                d = d.model_copy(update={"supersedes": None})
            self.n_comps += 1
            try:
                rows = sandbox.run_query(path, d.sql)
            except sandbox.QueryError:
                rows = []                       # the stale_result check reports the failing query
            comps.append(Computation(id=f"q{self.n_comps}", result=rows, **d.model_dump()))
        return Delta(agent="coder", round=rnd, computations=comps)

    # -- one hop, with check retries -----------------------------------------------------------------
    def _items(self, role: str, delta: Delta) -> list:
        return delta.claims if role == "researcher" else delta.computations

    def _delta(self, role: str, rnd: int, items: list) -> Delta:
        return Delta(agent=role, round=rnd, **({"claims": items} if role == "researcher" else {"computations": items}))

    def hop(self, role: str, rnd: int, parts: tuple[str, ...], note: str = "") -> Delta | None:
        """Researcher and Coder hops merge item by item: items that pass the checks are kept; failing items go back
        to their author alone, and a retry can fix or replace them but cannot remove the kept ones. A failing item
        a retry leaves out is logged as dropped. The Reviewer's brief is one answer and is retried whole."""
        itemised = role in ("researcher", "coder")
        extra, kept, pending = note, [], []          # pending: (item, [issues]) from the latest attempt
        best: Delta | None = None
        output = {"researcher": ResearcherOut, "coder": CoderOut, "reviewer": ReviewerOut}[role]
        for attempt in range(MAX_CHECK_RETRIES + 1):
            base = self.case.merge(self._delta(role, rnd, kept)) if itemised and kept else self.case
            path = db.build(base, self.workdir / f"{self.case.task.id}.sqlite")
            tools = {"researcher": search_tools(self.search), "coder": [sql_tool(path)],
                     "reviewer": search_tools(self.search)}[role]
            t0 = time.perf_counter()
            turn = ask(role, self.case, tools, output, extra=extra, parts=parts)
            issues: list[Issue] = []
            n_new = n_dropped = 0
            trailing = False
            truncated = bool(turn.calls) and turn.calls[-1]["finish"] == "length"
            salvaged = 0
            try:
                body, trailing = first_json(turn.text)
                if truncated and itemised:          # cut off at the limit: keep every complete, distinct item
                    key, draft = ("claims", ClaimDraft) if role == "researcher" else ("computations", ComputationDraft)
                    seen, items = set(), []
                    for obj in salvage_items(turn.text, key):
                        sig = json.dumps(obj, sort_keys=True)
                        if sig in seen:
                            continue
                        seen.add(sig)
                        try:
                            items.append(TypeAdapter(draft).validate_python(obj))
                        except ValidationError:
                            continue
                    salvaged = len(items)
                    out = output.model_validate({key: [x.model_dump() for x in items]})
                else:
                    out = output.model_validate_json(body)
                if role == "researcher":
                    delta = self._claims(out, rnd)
                elif role == "coder":
                    delta = self._comps(out, rnd, path)
                else:
                    delta = Delta(agent="reviewer", round=rnd, verdicts=out.verdicts, findings=out.findings)
                issues = check(base, delta, self.search.by_id)
                if itemised:
                    new = self._items(role, delta)
                    n_new = len(new)
                    if attempt > 0:
                        n_dropped = max(0, len(pending) - n_new)
                    bad_ids = {i.target for i in issues}
                    kept += [x for x in new if x.id not in bad_ids]
                    pending = [(x, [i for i in issues if i.target == x.id]) for x in new if x.id in bad_ids]
                    issues = [i for _, iss in pending for i in iss]
                    best = self._delta(role, rnd, kept + [x for x, _ in pending])
                else:
                    best = delta
            except (ValidationError, ValueError) as e:
                why = ("the API rejected the request (" + turn.calls[-1]["finish"] + ")" if turn.rejected
                       else f"Your answer did not validate: {str(e)[:600]}")
                issues = [Issue("api_rejected" if turn.rejected else "invalid_output", "-", role, why)]
            self.log.append({"role": role, "round": rnd, "attempt": attempt, "rejected": turn.rejected,
                             "input_tokens": turn.input_tokens, "output_tokens": turn.output_tokens,
                             "calls": len(turn.calls), "tool_calls": turn.tool_calls,
                             "latency_s": round(time.perf_counter() - t0, 1), "trailing_text": trailing,
                             "truncated": truncated, "salvaged": salvaged, "items_returned": n_new, "items_kept": len(kept), "items_pending": len(pending),
                             "dropped_on_check": n_dropped, "issues": [i.__dict__ for i in issues]})
            if not issues or attempt == MAX_CHECK_RETRIES:
                break
            if itemised and pending and not any(i.check in ("invalid_output", "api_rejected") for i in issues):
                failing = "\n".join(f"- {x.model_dump_json(exclude={'supersedes', 'result'})}\n  problem: "
                                     + " ".join(i.message for i in iss) for x, iss in pending)
                what = "claims" if role == "researcher" else "computations"
                extra = (note + "\n\n" if note else "") + (
                    f"Your other {what} were accepted. These {len(pending)} failed the checks:\n{failing}\n\n"
                    f"Return corrected versions of these {what} only, in the same format. Leave one out only if "
                    "the filings do not support it.")
            elif itemised and kept and not pending:
                break
            else:
                extra = (note + "\n\n" if note else "") + (
                    "Your last answer was:\n" + turn.text[:8000] + "\n\nIt was checked and has problems. "
                    "Return the whole answer again, corrected:\n" + "\n".join(f"- {i.message}" for i in issues))
        if best is not None:                      # merge what passed, and what still fails with its problems logged
            self.case = self.case.merge(best)
            return best
        return None

    # -- the whole task ------------------------------------------------------------------------------
    def run(self) -> CaseFile:
        self.hop("researcher", 1, ())
        self.hop("coder", 1, ("claims",))
        rev = self.hop("reviewer", 1, ("claims", "computations"))
        for rnd in range(2, 2 + MAX_FIX_ROUNDS):
            bad = [v for v in (rev.verdicts if rev else []) if v.status != "ok"]
            if not bad:
                break
            fixes = "\n".join(f"- {v.target}: {v.status}. {v.reason} Fix: {v.fix or '-'}" for v in bad)
            if any(v.target.startswith("c") for v in bad):
                self.hop("researcher", rnd, ("claims",), note="The Reviewer sent these back:\n" + fixes)
            self.hop("coder", rnd, ("claims", "computations"),
                     note="The Reviewer's verdicts (recompute anything they affect, superseding the old "
                          "computation):\n" + fixes)
            rev = self.hop("reviewer", rnd, ("claims", "computations", "verdicts"))
        return self.case
