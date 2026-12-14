"""The assembler: decide what goes into a request, never exceed the budget, record why.

A request is built in order:

1. `required` items. If they do not fit, the request fails and nothing else is considered.
2. `stages`, one after another. Each stage hands its items to a strategy, which may spend
   whatever budget the earlier stages left.

Every item ends up as a Decision with a reason, kept or not.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from .strategies import knapsack

KEPT_REASON = {
    "order": "Fits in order",
    "bm25": "High score",
    "density": "High score per token",
}


class Item(BaseModel):
    id: str
    cat: str                      # prompt | reply | tool | doc
    name: str
    sub: str = ""
    n: int                        # token cost
    score: float = 0.0            # estimated usefulness; strategies other than "order" need it
    blocked: str = ""             # a reason this item cannot be chosen, decided before selection
    meta: dict[str, Any] = Field(default_factory=dict)


class Stage(BaseModel):
    items: list[Item]
    strategy: str = "order"
    pinned: set[str] = Field(default_factory=set)
    kept_reason: str = ""         # overrides the strategy's default wording for kept items


class Decision(Item):
    keep: bool
    reason: str
    fixed: bool = False


class Assembly(BaseModel):
    budget: int
    used: int
    free: int
    failed: bool
    required_total: int
    decisions: list[Decision]

    def kept(self, cat: str | None = None) -> list[Decision]:
        return [d for d in self.decisions if d.keep and (cat is None or d.cat == cat)]

    def tokens(self, cat: str) -> int:
        return sum(d.n for d in self.kept(cat))

    def by_id(self) -> dict[str, Decision]:
        return {d.id: d for d in self.decisions}


def _decide(item: Item, keep: bool, reason: str, fixed: bool = False) -> Decision:
    return Decision(**item.model_dump(), keep=keep, reason=reason, fixed=fixed)


def _place(stage: Stage, capacity: int) -> tuple[list[Decision], int]:
    """Run one stage. Returns its decisions, in the order considered, and the tokens it used."""
    state: dict[str, tuple[bool, str]] = {}
    used = 0

    def take(item: Item, label: str) -> bool:
        nonlocal used
        if used + item.n <= capacity:
            used += item.n
            state[item.id] = (True, label)
            return True
        state[item.id] = (False, "Over budget")
        return False

    pool = []
    for item in stage.items:
        if item.blocked:
            state[item.id] = (False, item.blocked)
        else:
            pool.append(item)
    pinned = [i for i in pool if i.id in stage.pinned]
    rest = [i for i in pool if i.id not in stage.pinned]
    for item in pinned:
        take(item, "Pinned")

    order = list(stage.items)
    if stage.strategy == "order":
        for item in rest:
            take(item, stage.kept_reason or KEPT_REASON["order"])
    else:
        if stage.strategy == "density":
            ranked = sorted((i for i in rest if i.score > 0), key=lambda i: -(i.score / i.n))
        else:
            ranked = sorted((i for i in rest if i.score > 0), key=lambda i: -i.score)
        for item in rest:
            if item.score <= 0:
                state[item.id] = (False, "No match")
        if stage.strategy == "knap":
            chosen = knapsack([i.n for i in ranked], [i.score for i in ranked], capacity - used)
            for index, item in enumerate(ranked):
                if index in chosen:
                    take(item, "Best set")
            for index, item in enumerate(ranked):
                if index not in chosen and not take(item, "Fills leftover"):
                    state[item.id] = (False, "Not in best set")
        else:
            for item in ranked:
                take(item, KEPT_REASON[stage.strategy])
        position = {item.id: index for index, item in enumerate(ranked)}
        order = sorted(stage.items, key=lambda i: (i.id not in stage.pinned, position.get(i.id, 10**9)))

    return [_decide(item, *state[item.id]) for item in order], used


def assemble(budget: int, required: list[Item], stages: list[Stage]) -> Assembly:
    required_total = sum(item.n for item in required)
    failed = required_total > budget
    decisions = [_decide(item, not failed, "Does not fit" if failed else "Required", fixed=True)
                 for item in required]
    used = 0 if failed else required_total
    for stage in stages:
        if failed:
            decisions += [_decide(item, False, "Does not fit") for item in stage.items]
            continue
        placed, spent = _place(stage, budget - used)
        decisions += placed
        used += spent
    assert used <= budget, "assembled request exceeds the budget"
    return Assembly(budget=budget, used=used, free=max(budget - used, 0), failed=failed,
                    required_total=required_total, decisions=decisions)
