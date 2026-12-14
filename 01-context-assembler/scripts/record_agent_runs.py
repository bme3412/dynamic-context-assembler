"""Record real agent runs for Demo 2: every curated question under every context policy.

Needs OPENAI_API_KEY. Writes data/derived/agent_runs.json, which the API serves as-is.

    uv run python scripts/record_agent_runs.py            # all questions
    uv run python scripts/record_agent_runs.py 4          # one question
"""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from dotenv import load_dotenv

load_dotenv(ROOT / ".env")
load_dotenv(ROOT.parent / ".env")

from movies import agent

OUT = ROOT / "data" / "derived" / "agent_runs.json"


def main() -> None:
    only = [int(a) for a in sys.argv[1:]] or range(agent.LONG + 1)
    existing = json.loads(OUT.read_text())["runs"] if OUT.exists() else []
    runs = {(r["question"], r["policy"]): r for r in existing}
    for index in only:
        for policy in agent.POLICIES:
            if index == agent.LONG and policy == "found":
                continue  # for the long task the search finds every page, so it is the same run as "everything"
            r = agent.run(index, policy)
            runs[(index, policy)] = r
            print(f"q{index} {policy:<10} steps={len(r['steps'])} read={r['input_tokens']:>7,} "
                  f"cached={r['cached_tokens']:>7,} ok={r.get('matches')} {r.get('right', '')} | "
                  f"{(r.get('answer') or r.get('error') or '')[:110]!r}", flush=True)
    OUT.write_text(json.dumps({"recorded": date.today().isoformat(), **agent.meta(),
                               "runs": [runs[k] for k in sorted(runs)]}, ensure_ascii=False))
    print("wrote", OUT, f"{OUT.stat().st_size:,} bytes")


if __name__ == "__main__":
    main()
