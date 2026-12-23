"""The result as one chart, for the writeup: mean brief score per arm on dev and held-out, with the range across
runs. Every number is read from results/.

    uv run --extra dev python scripts/chart_result.py out.png [--card]
"""

from __future__ import annotations

import json
import statistics
import sys
from collections import defaultdict

import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties

from swarm.config import RESULTS, ROOT
from swarm.state import Task

COL = {"typed": "#257de0", "text": "#f47230"}
INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
BOLD = FontProperties(fname="/System/Library/Fonts/Supplemental/Arial Bold.ttf")


def scores() -> dict:
    split = {t.id: t.split for t in (Task.model_validate_json(x) for x in (ROOT / "tasks" / "tasks.jsonl").open())}
    runs = defaultdict(lambda: defaultdict(list))            # (arm, split) -> run -> scores
    for arm in COL:
        for p in (RESULTS / arm).glob("t*_r*.json"):
            tid, run = p.stem.split("_r")
            if run != "0":
                runs[(arm, split[tid])][run].append(json.loads(p.read_text())["score"])
    return {k: [statistics.mean(v) for v in rs.values()] for k, rs in runs.items()}


def main(out: str, card: bool) -> None:
    s = scores()
    k = 1.45 if card else 1.0
    plt.rcParams.update({"font.family": "Arial", "font.size": 15 * k})
    BOLD.set_size(16 * k)
    fig, ax = plt.subplots(figsize=(16, 9) if card else (13.8, 6.4), dpi=100)
    groups = [("dev", "21 dev tasks, 2 runs"), ("heldout", "9 held-out tasks, 1 run")]
    w = 0.34
    for g, (sp, label) in enumerate(groups):
        for j, arm in enumerate(("typed", "text")):
            vals = s[(arm, sp)]
            m = statistics.mean(vals)
            x = g + (j - 0.5) * (w + 0.04)
            ax.bar(x, m, width=w, color=COL[arm])
            if len(vals) > 1:
                ax.plot([x, x], [min(vals), max(vals)], color=INK, lw=2)
                for v in (min(vals), max(vals)):
                    ax.plot([x - 0.05, x + 0.05], [v, v], color=INK, lw=2)
            ax.text(x, 0.04, f"{m:.2f}", ha="center", va="bottom", color="white", fontproperties=BOLD)
            ax.text(x, -0.04, "typed state" if arm == "typed" else "prose", ha="center", va="top", color=INK,
                    fontsize=14 * k)
        ax.text(g, -0.13, label, ha="center", va="top", color=MUTED, fontsize=13 * k)
    ax.set_xlim(-0.6, 1.6)
    ax.set_ylim(0, 1)
    ax.set_xticks([])
    ax.set_yticks([0, 0.25, 0.5, 0.75, 1.0])
    ax.tick_params(axis="y", colors=MUTED, length=0, labelsize=13 * k)
    ax.grid(axis="y", color=GRID, lw=1)
    ax.set_axisbelow(True)
    for sp_ in ax.spines.values():
        sp_.set_visible(False)
    ax.set_ylabel("Brief score (1 = every finding right)", color=MUTED, fontsize=13 * k, labelpad=10)
    fig.subplots_adjust(left=0.1, right=0.98, top=0.95, bottom=0.2)
    fig.savefig(out, facecolor="white")


if __name__ == "__main__":
    main(sys.argv[1], "--card" in sys.argv)
