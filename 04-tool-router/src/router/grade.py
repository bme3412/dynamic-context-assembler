"""Grade one routed answer: was the call right, and was the answer right?

- call_correct: the plan, executed, returns the same set as the gold plan executed. Plans are compared by result
  because different plans can mean the same thing (two filters in either order).
- call_exact: the plan is the gold plan, field for field (secondary: it shows how plans differ).
- answer F1: the executed set against the hand-labelled answer key, by id. Ids are exact, so no name matching is
  needed; level 0 (free SQL, names) is graded with 03's name matcher in phase 3.
"""

from __future__ import annotations

from .execute import run
from .gold_plan import gold_plan
from .graph import Graph
from .plan import Plan


def f1(pred: set[str], gold: set[str]) -> tuple[float, float, float]:
    if not pred and not gold:
        return 1.0, 1.0, 1.0
    tp = len(pred & gold)
    p = tp / len(pred) if pred else 0.0
    r = tp / len(gold) if gold else 0.0
    return p, r, (2 * p * r / (p + r) if p + r else 0.0)


def grade(q: dict, routed: dict, g: Graph) -> dict:
    gold = gold_plan(q)
    gold_set = run(gold, g)
    key = {a["id"].removeprefix("org:") for a in q["answer"]}
    out = {"call_correct": False, "call_exact": False, "answers": [], "precision": 0.0, "recall": 0.0, "f1": 0.0}
    if routed["valid"]:
        p = Plan.model_validate(routed["plan"])
        got = run(p, g)
        out["answers"] = sorted(got)
        out["call_correct"] = got == gold_set
        out["call_exact"] = p == gold
        out["precision"], out["recall"], out["f1"] = f1(got, key)
    out["gold_plan"] = gold.model_dump(mode="json")
    return out
