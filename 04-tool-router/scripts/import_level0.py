"""Level 0: project 03's stored text-to-SQL runs, regraded with this project's grader.

03's SQL answers are names ("TAIWAN SEMICONDUCTOR MANUFACTURING CO LTD", "NVDA"). Each is mapped to an id with
the same rule the graph loader uses (an id or ticker as written, else 03's name matcher); a name that maps to no id
counts as a wrong answer. Then the call is "correct" when the mapped set equals the gold plan's result, and F1 is
by id, exactly as for levels 1-5. 03's own F1 is kept beside it (`f1_03`) so the two graders can be compared.

    uv run python scripts/import_level0.py              # dev -> results/ladder/dev_L0_r<run>.jsonl
    uv run python scripts/import_level0.py heldout      # only in phase 6, with every other level's held-out run
"""

from __future__ import annotations

import json
import sys

from router.config import EVAL, REFERENCE, RESULTS, SETS
from router.entities import ENTITIES, key_of
from router.execute import run
from router.gold_plan import gold_plan
from router.grade import f1
from router.graph import load

RUNS = {"dev": ["sql_supply_v3", "sql_supply_v3_r2", "sql_supply_v3_r3"],
        "heldout": ["sql_heldout_after", "sql_heldout_after_r2", "sql_heldout_after_r3"]}


def to_id(name: str) -> str | None:
    return name if name in ENTITIES else key_of(name, None)


def main() -> None:
    g = load()
    for name in sys.argv[1:] or ["dev"]:
        files = RUNS[name]
        qs = {q["id"]: q for q in map(json.loads, (EVAL / SETS[name]).open())}
        for k, f in enumerate(files, 1):
            rows = []
            for r in map(json.loads, (REFERENCE / "level0" / f"{f}.jsonl").open()):
                q = qs[r["id"]]
                ids = {to_id(n) for n in r["predicted"]}
                unmapped = [n for n in r["predicted"] if to_id(n) is None]
                got = {i for i in ids if i} | {f"?{n}" for n in unmapped}
                gp = gold_plan(q)
                key = {a["id"].removeprefix("org:") for a in q["answer"]}
                p, rc, f = f1(got, key)
                ran = r.get("error") is None
                rows.append({"id": r["id"], "type": r["type"], "hops": r["hops"], "question": r["question"],
                             "model": r.get("model", "gpt-4.1-mini"), "level": 0, "raw": r["sql"],
                             "parsed": ran, "valid": ran, "plan": None, "error": r.get("error"),
                             "input_tokens": r["input_tokens"], "cached_tokens": 0,
                             "output_tokens": r["output_tokens"], "latency_s": round(r["llm_ms"] / 1000, 2),
                             "attempts": r.get("attempts"), "answers": sorted(got), "unmapped": unmapped,
                             "call_correct": got == run(gp, g), "call_exact": False,
                             "precision": p, "recall": rc, "f1": f, "f1_03": r["f1"],
                             "gold_plan": gp.model_dump(mode="json")})
            out = RESULTS / "ladder" / f"{name}_L0_r{k}.jsonl"
            out.write_text("".join(json.dumps(x) + "\n" for x in rows))
            diff = [(x["id"], round(x["f1"], 3), round(x["f1_03"], 3)) for x in rows if abs(x["f1"] - x["f1_03"]) > 1e-9]
            print(f"{out.name}: {len(rows)} rows, call correct {sum(x['call_correct'] for x in rows)}, "
                  f"F1 {sum(x['f1'] for x in rows) / len(rows):.3f} (03's grader "
                  f"{sum(x['f1_03'] for x in rows) / len(rows):.3f}); graders differ on {diff}")


if __name__ == "__main__":
    main()
