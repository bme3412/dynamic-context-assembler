"""Level 4's semantic checks: rules about meaning that a JSON Schema can't hold. Each returns messages written for
the model, saying what is wrong and how to fix it.

Hard checks name a plan that can't be what the question meant; level 4 asks for a new plan.
- chained_kind: a supplier (or customer) step that sets a kind, straight after a step in the same direction. Steps
  apply in sequence, so this takes the suppliers *of the suppliers*; a question listing several kinds wants one
  step with kind null. (The error behind 16 of strict mode's 19 wrong calls on dev.)
- narrowing_intersect: intersecting the current set with the same steps plus a kind. That keeps only that kind,
  which is never what "customers or distributors" means.
- redundant_intersect: intersecting with the very steps already taken; it changes nothing.

Soft check: tells the model, and accepts the same plan if the model confirms it.
- empty_step: a step leaves no companies. Often a backwards direction; but the graph has gaps (it holds no supplier
  of Microchip, though Microchip's 10-K names SMIC), so an empty answer can be the right plan.

None of these fires on any of the 53 gold plans (tests/test_validators.py), except empty_step on the one gold plan
that meets a gap in the graph.
"""

from __future__ import annotations

from dataclasses import dataclass

from .execute import run
from .graph import Graph
from .plan import Customers, Intersect, Plan, Suppliers

SUPPLY = (Suppliers, Customers)


@dataclass(frozen=True)
class Issue:
    check: str
    hard: bool
    message: str


def _supply_ops(steps) -> list[tuple[str, str | None]]:
    return [(s.op, s.kind) for s in steps if isinstance(s, SUPPLY)]


def _structural(p: Plan, where: str = "") -> list[Issue]:
    out = []
    for i, s in enumerate(p.steps):
        n = f"{where}step {i + 1}"
        prev = p.steps[i - 1] if i else None
        if isinstance(s, SUPPLY) and s.kind is not None and isinstance(prev, SUPPLY) and prev.op == s.op:
            out.append(Issue("chained_kind", True,
                f"{n} takes the {s.op} (kind {s.kind}) of the {prev.op} found by the step before it: steps apply in "
                f"sequence, so this goes one more link out. If the question lists several kinds of {s.op}, or asks "
                f"for {s.op} in general, use one step with kind null instead of a step per kind."))
        if isinstance(s, Intersect):
            o = s.other
            prefix = p.steps[:i]
            if o.start == p.start and list(o.steps) == list(prefix):
                out.append(Issue("redundant_intersect", True,
                    f"{n} intersects with the same steps already taken, which changes nothing. Remove it."))
            elif o.start == p.start and len(o.steps) == len(prefix) and all(
                    type(a) is type(b) and (a == b or (isinstance(a, SUPPLY) and a.kind is not None
                                                       and a.model_copy(update={"kind": None}) == b))
                    for a, b in zip(o.steps, prefix, strict=True)):
                out.append(Issue("narrowing_intersect", True,
                    f"{n} intersects the set with the same steps limited to one kind, which keeps only that kind. "
                    f"If the question asks for several kinds, or for {o.steps[-1].op} in general, use one step with "
                    f"kind null and no intersect."))
            out += _structural(o, f"{n}'s other plan, ")
    return out


def _empty(p: Plan, g: Graph) -> list[Issue]:
    for i in range(1, len(p.steps) + 1):
        if not run(Plan(start=p.start, steps=p.steps[:i]), g):
            s = p.steps[i - 1]
            hint = ""
            if isinstance(s, SUPPLY):
                other = "customers" if s.op == "suppliers" else "suppliers"
                hint = (f" Check the direction: {s.op} are the companies that "
                        f"{'sell to' if s.op == 'suppliers' else 'buy from'} the current set; {other} is the reverse.")
            return [Issue("empty_step", False,
                f"After step {i} ({s.op}) no companies are left, so the plan answers nothing.{hint} The graph can "
                f"be incomplete: if you are sure the plan is right, return it unchanged.")]
    return []


def check(p: Plan, g: Graph) -> list[Issue]:
    return _structural(p) + _empty(p, g)
