"""The held-out results as one chart, for the writeup: mean answer F1 per level over three runs, with the range
across runs, and 03's perfect query as a dashed line. Every number is read from results/.

    uv run --extra dev python scripts/chart_heldout.py out.png            # the article chart, 1380 x 640
    uv run --extra dev python scripts/chart_heldout.py out.png --card     # 16:9, larger text, for the home card
"""

from __future__ import annotations

import json
import statistics
import sys

import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties

from router.config import REFERENCE, RESULTS

LEVELS = [(0, "Free SQL (project 03)"), (1, "Format described in the prompt"), (2, "JSON mode"),
          (3, "Strict structured outputs"), (4, "Strict + semantic checks + retry")]
BLUE, INK, MUTED, GRID = "#257de0", "#191919", "#666666", "#e6e6e6"
BOLD = FontProperties(fname="/System/Library/Fonts/Supplemental/Arial Bold.ttf", size=16)


def runs(level: int) -> list[float]:
    return [statistics.mean(json.loads(x)["f1"] for x in p.open())
            for p in sorted((RESULTS / "ladder").glob(f"heldout_L{level}_r*.jsonl"))]


def main(out: str, card: bool = False) -> None:
    ceiling = statistics.mean(json.loads(x)["f1"] for x in (REFERENCE / "supply_ceiling_heldout.jsonl").open())
    k = 1.45 if card else 1.0                                   # text scale
    plt.rcParams.update({"font.family": "Arial", "font.size": 15 * k})
    BOLD.set_size(16 * k)
    fig, ax = plt.subplots(figsize=(16, 9) if card else (13.8, 6.4), dpi=100)
    ys = list(range(len(LEVELS)))[::-1]
    for y, (lv, name) in zip(ys, LEVELS, strict=True):
        r = runs(lv)
        m = statistics.mean(r)
        ax.barh(y, m, height=0.56, color=BLUE)
        if max(r) > min(r):
            ax.plot([min(r), max(r)], [y, y], color=INK, lw=2, solid_capstyle="butt")
            for x in (min(r), max(r)):
                ax.plot([x, x], [y - 0.1, y + 0.1], color=INK, lw=2)
        ax.text(min(m, min(r)) - 0.015, y, f"{m:.2f}", va="center", ha="right", color="white", fontproperties=BOLD)
        ax.text(-0.015, y, f"L{lv}  {name}", va="center", ha="right", color=INK, fontsize=15 * k)
    ax.axvline(ceiling, color=MUTED, lw=1.5, ls=(0, (5, 4)))
    ax.text(ceiling, len(LEVELS) - 0.35, f"Perfect query (no model) {ceiling:.2f}", ha="right", va="bottom",
            color=MUTED, fontsize=13 * k)
    ax.set_xlim(0, 1)
    ax.set_ylim(-0.6, len(LEVELS) - 0.2)
    ax.set_xticks([0, 0.25, 0.5, 0.75, 1.0])
    ax.tick_params(axis="x", colors=MUTED, length=0, labelsize=13 * k)
    ax.set_yticks([])
    ax.grid(axis="x", color=GRID, lw=1)
    ax.set_axisbelow(True)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_xlabel("Answer F1 on the 22 held-out questions (mean of three runs; line = range)", color=MUTED,
                  fontsize=13 * k, labelpad=10)
    fig.subplots_adjust(left=0.40 if card else 0.30, right=0.97, top=0.92, bottom=0.14)
    fig.savefig(out, facecolor="white")


if __name__ == "__main__":
    main(sys.argv[1], "--card" in sys.argv)
