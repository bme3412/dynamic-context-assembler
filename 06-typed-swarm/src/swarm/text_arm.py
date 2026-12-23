"""The text arm: the same three agents, tools and task text, handing on prose instead of a CaseFile.

The Researcher writes 'Facts found, with sources'; the Coder gets that prose and a database holding only the
company list, so it must write the facts into its queries itself; the Reviewer writes 'Review' with send-back
lines and ends with the brief, one 'FINDING | ...' line per finding. No handoff checks: there is nothing typed to
check. Every hop's text is kept, for scoring drift in prose (phase 5).
"""

from __future__ import annotations

import re
import time
from pathlib import Path

from . import db
from .agents import ROUNDS, search_tools, sql_tool
from .aliases import find_ids
from .llm import run_turn
from .prompts import ROLE, TEXT, task_text
from .search import Search
from .state import VOCAB, CaseFile, Finding, Task

MAX_FIX_ROUNDS = 2
MEASURES = {"suppliers", "foundry_peers", "shared_suppliers", "rivals_with_subsidiaries", "subsidiary_count"}


def parse_brief(text: str) -> list[Finding]:
    """The Reviewer's 'FINDING | measure | subject | jurisdiction | companies | count' lines, names to ids."""
    out = []
    for line in text.splitlines():
        parts = [p.strip() for p in line.strip().strip("*`").split("|")]
        if len(parts) < 6 or parts[0].upper() != "FINDING" or parts[1] not in MEASURES:
            continue
        subj = find_ids(parts[2]) if parts[2] not in ("-", "") else []
        jur = parts[3] if parts[3] in VOCAB["jurisdictions"] else None
        comps = find_ids(parts[4]) if parts[4] not in ("-", "") else []
        m = re.search(r"\d+", parts[5])
        try:
            out.append(Finding(measure=parts[1], subject=subj[0] if subj else None, jurisdiction=jur,
                               statement=line.strip(), companies=comps, count=int(m.group()) if m else None,
                               supported_by=["prose"]))
        except ValueError:
            continue
    return out


class TextRun:
    def __init__(self, task: Task, search: Search, workdir: Path):
        self.task, self.search, self.workdir = task, search, workdir
        self.hops: list[dict] = []           # {agent, round, text}
        self.log: list[dict] = []
        self.path = db.build(CaseFile(task=task), workdir / f"{task.id}_text.sqlite")   # companies only

    def latest(self, agent: str) -> str:
        return next((h["text"] for h in reversed(self.hops) if h["agent"] == agent), "")

    def hop(self, role: str, rnd: int, context: str, note: str = "") -> str:
        user = task_text(self.task) + ("\n\n" + context if context else "") + ("\n\n" + note if note else "")
        msgs = [{"role": "system", "content": ROLE[role] + "\n\n" + TEXT[role]}, {"role": "user", "content": user}]
        tools = sql_tool(self.path) if role == "coder" else None
        t0 = time.perf_counter()
        turn = run_turn(msgs, [tools] if tools else search_tools(self.search), None, max_rounds=ROUNDS[role])
        self.hops.append({"agent": role, "round": rnd, "text": turn.text})
        self.log.append({"role": role, "round": rnd, "attempt": 0, "rejected": turn.rejected,
                         "input_tokens": turn.input_tokens, "output_tokens": turn.output_tokens,
                         "calls": len(turn.calls), "tool_calls": turn.tool_calls,
                         "latency_s": round(time.perf_counter() - t0, 1), "issues": []})
        return turn.text

    def run(self) -> list[Finding]:
        facts = self.hop("researcher", 1, "")
        work = self.hop("coder", 1, "The Researcher's facts:\n" + facts)
        review = self.hop("reviewer", 1, "The Researcher's facts:\n" + facts + "\n\nThe Coder's work:\n" + work)
        for rnd in range(2, 2 + MAX_FIX_ROUNDS):
            to_r = [ln.split(":", 1)[1].strip() for ln in review.splitlines()
                    if ln.strip().upper().startswith("SEND BACK TO RESEARCHER:")]
            to_c = [ln.split(":", 1)[1].strip() for ln in review.splitlines()
                    if ln.strip().upper().startswith("SEND BACK TO CODER:")]
            if not to_r and not to_c:
                break
            if to_r:
                facts = self.hop("researcher", rnd, "Your facts so far:\n" + facts,
                                 note="The Reviewer sent these back; write your corrected facts in full:\n- "
                                      + "\n- ".join(to_r))
            work = self.hop("coder", rnd, "The Researcher's facts:\n" + facts + "\n\nYour work so far:\n" + work,
                            note="Redo what the Reviewer sent back, and write your corrected work in full:\n- "
                                 + "\n- ".join(to_c or ["the facts changed; recompute"]))
            review = self.hop("reviewer", rnd, "The Researcher's facts:\n" + facts + "\n\nThe Coder's work:\n" + work)
        return parse_brief(review)
