"""Ways to choose which optional items get the remaining budget."""

from __future__ import annotations

import math

import numpy as np

STRATEGIES = [
    {"id": "order", "name": "Search order",
     "desc": "Takes each page or passage in the order the search returned it, and keeps it if it still fits."},
    {"id": "bm25", "name": "Best match first",
     "desc": "Scores each page or passage by how well its words match the question, then keeps the best "
             "matches that fit."},
    {"id": "density", "name": "Best match per token",
     "desc": "Divides each match score by the token cost, so short, relevant pieces go in first."},
    {"id": "knap", "name": "Best combination",
     "desc": "Looks for the combination with the highest total match score that fits. This is the "
             "classic knapsack problem."},
]
STRATEGY_IDS = [s["id"] for s in STRATEGIES]

# Capacity is bucketed so the table stays small. Weights round up, so a chosen set never overflows.
_MAX_CELLS = 2048


def knapsack(weights: list[int], values: list[float], capacity: int) -> set[int]:
    """0/1 knapsack. Returns the indexes of the chosen items."""
    if capacity <= 0 or not weights:
        return set()
    grain = max(1, math.ceil(capacity / _MAX_CELLS))
    width = capacity // grain
    w = [math.ceil(x / grain) for x in weights]
    best = np.zeros(width + 1)
    take = np.zeros((len(weights), width + 1), dtype=bool)
    for i, (wi, value) in enumerate(zip(w, values)):
        if wi > width:
            continue
        if wi == 0:
            better = np.full(width + 1, value > 0)
            best = np.where(better, best + value, best)
            take[i] = better
            continue
        candidate = best[:-wi] + value
        better = candidate > best[wi:]
        best[wi:] = np.where(better, candidate, best[wi:])
        take[i, wi:] = better
    chosen, c = set(), width
    for i in range(len(weights) - 1, -1, -1):
        if take[i, c]:
            chosen.add(i)
            c -= w[i]
    return chosen
