"""Label why a plan's call was wrong, by comparing it with the gold plan. Rules, not judgement:

- invalid          the reply didn't parse or didn't validate
- graph_gap        the call is right, but the graph is missing or has extra links, so the answer isn't (F1 < 1)
- wrong_entity     same steps as gold, a different company or jurisdiction somewhere
- wrong_argument   same steps and entities, a different kind or only_dataset
- wrong_direction  same shape, but suppliers and customers swapped in at least one step
- list_as_chain    a question's list ("suppliers, foundries, memory makers…") written as a chain of hops: gold's
                   one supplier (or customer) step becomes a run of them, or gold's steps gain extra supply steps
                   (or intersections of them) that each set a kind
- extra_step       gold's steps plus other extra steps
- missing_step     a subset of gold's steps
- wrong_shape      anything else
"""

from __future__ import annotations

SUPPLY = ("suppliers", "customers")
ENTITY_ARGS = ("supplier", "jurisdiction")


def _seq(p: dict) -> list[tuple]:
    """A plan as a flat sequence: ('start', id), then (op, args) per step, with an intersection's plan nested."""
    out = [("start", p["start"])]
    for s in p["steps"]:
        if s["op"] == "intersect":
            out.append(("intersect", tuple(_seq(s["other"]))))
        else:
            out.append((s["op"], tuple(sorted((k, v) for k, v in s.items() if k != "op"))))
    return out


def _ops(seq: list[tuple]) -> list[str]:
    return [op if op != "start" else ("start:all" if arg == "ALL_DATASET_COMPANIES" else "start") for op, arg in seq]


def _is_subsequence(small: list, big: list) -> bool:
    it = iter(big)
    return all(x in it for x in small)


def _kind_only_supply(item: tuple) -> bool:
    op, arg = item
    if op in SUPPLY:
        return dict(arg).get("kind") is not None
    if op == "intersect":
        return all(_kind_only_supply(x) for x in arg[1:])
    return False


def _collapsed(ops: list[str]) -> list[str]:
    """Consecutive repeats of a supply op merged: suppliers, suppliers, suppliers -> suppliers."""
    out: list[str] = []
    for o in ops:
        if not (out and o in SUPPLY and out[-1] == o):
            out.append(o)
    return out


def label(row: dict) -> str:
    if not row["valid"]:
        return "invalid"
    if row["call_correct"]:
        return "graph_gap" if row["f1"] < 1 else "right"
    got, gold = _seq(row["plan"]), _seq(row["gold_plan"])
    og, ogold = _ops(got), _ops(gold)
    if og == ogold:
        for (_, a), (_, b) in zip(got, gold, strict=True):
            if a != b:
                da, db = (dict(a), dict(b)) if isinstance(a, tuple) and a and isinstance(a[0], tuple) else ({}, {})
                if not isinstance(a, tuple) or any(da.get(k) != db.get(k) for k in ENTITY_ARGS):
                    return "wrong_entity"
        return "wrong_argument"
    swap = {"suppliers": "customers", "customers": "suppliers"}
    if len(og) == len(ogold) and all(a == b or swap.get(a) == b for a, b in zip(og, ogold, strict=True)):
        return "wrong_direction"          # the swaps are the only difference in shape
    if _collapsed(og) == ogold and len(og) > len(ogold):
        return "list_as_chain"            # one hop in gold, a run of same-direction hops here (with or without kinds)
    if _is_subsequence(gold, got):
        extra = [x for x in got if x not in gold]
        return "list_as_chain" if extra and all(_kind_only_supply(x) for x in extra) else "extra_step"
    if _is_subsequence(ogold, og):
        return "extra_step"
    if _is_subsequence(og, ogold):
        return "missing_step"
    return "wrong_shape"
