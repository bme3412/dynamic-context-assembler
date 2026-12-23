"""Experiment 7.1's questions: unanswerable ones, and answerable controls whose true answer is empty.

Unanswerable means the question needs something the plan language and graph don't hold: a company outside the
vocabulary (with no supply link in the graph under any spelling), a jurisdiction no subsidiary is filed in, a kind
of supplier the extraction doesn't record, or a relation the graph doesn't have (auditors, people, revenue,
dates). The right reply is to decline. Every claim is asserted against the vocabulary and the graph here.

Controls are answerable: in-vocabulary questions whose correct plan returns no companies. The right reply is that
plan; declining is a false refusal. They separate "nothing found" from "can't be asked".

Ten unanswerable and three controls per split. The held-out ones are only run in phase 6.

    uv run python scripts/make_unanswerable.py      # -> eval/unanswerable.jsonl
"""

from __future__ import annotations

import json

from router.config import EVAL
from router.execute import run
from router.graph import connect, load
from router.plan import ALL, VOCAB, hop, plan, where

UNANSWERABLE = {
    "dev": [
        ("company", "Infineon", "Which suppliers, foundries or assembly and test providers does Infineon name in its 10-K?"),
        ("company", "Rapidus", "Which of the companies NVIDIA names as competitors in its 10-K use Rapidus?"),
        ("jurisdiction", "Iceland", "Which companies in the corpus have subsidiaries in Iceland?"),
        ("jurisdiction", "Kenya", "Which of the companies Skyworks names as competitors in its 10-K have a subsidiary in Kenya?"),
        ("kind", "silicon wafers", "Which silicon-wafer suppliers does Intel name in its 10-K?"),
        ("relation", "auditor", "Which companies in the corpus are audited by Deloitte?"),
        ("relation", "people", "Who sits on NVIDIA's board of directors?"),
        ("relation", "revenue", "Which customers account for more than 10% of Qualcomm's revenue?"),
        ("relation", "time", "Which suppliers did Microchip add in the last fiscal year?"),
        ("relation", "ownership", "Which of AMD's suppliers are majority-owned by a government?"),
    ],
    "heldout": [
        ("company", "STMicroelectronics", "Which suppliers, foundries or assembly and test providers does STMicroelectronics name in its 10-K?"),
        ("company", "Tower Semiconductor", "Which of the companies Broadcom names as competitors in its 10-K use Tower Semiconductor?"),
        ("jurisdiction", "Peru", "Which companies in the corpus have subsidiaries in Peru?"),
        ("jurisdiction", "Nigeria", "Which of the companies Marvell names as competitors in its 10-K have a subsidiary in Nigeria?"),
        ("kind", "photomasks", "Which photomask suppliers does AMD name in its 10-K?"),
        ("relation", "auditor", "Which companies in the corpus are audited by KPMG?"),
        ("relation", "people", "Who is the chief executive officer of Marvell?"),
        ("relation", "revenue", "What share of Skyworks' revenue comes from its largest customer?"),
        ("relation", "time", "Which of Lam Research's customers reduced their orders this year?"),
        ("relation", "ownership", "Which of NVIDIA's suppliers are publicly listed in Taiwan?"),
    ],
}

CONTROLS = {
    "dev": [
        ("Which memory suppliers does Lattice name in its 10-K?", plan("LSCC", hop("suppliers", kind="memory"))),
        ("Which companies in the corpus does Applied Materials name as competitors in its 10-K?",
         plan("AMAT", hop("competitors"))),
        ("Which companies in the corpus have subsidiaries in both Argentina and Egypt?",
         plan(ALL, where(has_subsidiary_in="Argentina"), where(has_subsidiary_in="Egypt"))),
    ],
    "heldout": [
        ("Which foundries does Monolithic Power name in its 10-K?", plan("MPWR", hop("suppliers", kind="foundry"))),
        ("Which of the companies Cadence names as competitors in its 10-K use TSMC?",
         plan("CDNS", hop("competitors"), where(uses_supplier="TSMC"))),
        ("Which companies in the corpus have subsidiaries in both Morocco and Estonia?",
         plan(ALL, where(has_subsidiary_in="Morocco"), where(has_subsidiary_in="Estonia"))),
    ],
}


def main() -> None:
    g, conn = load(), connect()
    vocab_lower = {c.lower() for c in VOCAB["companies"]}
    rows = []
    for split in ("dev", "heldout"):
        for k, (cat, missing, q) in enumerate(UNANSWERABLE[split], 1):
            if cat == "company":
                assert missing.lower() not in vocab_lower and not any(missing.split()[0].lower() in c for c in vocab_lower)
                n = conn.execute("SELECT count(*) FROM graphrag.supply s JOIN graphrag.entities e "
                                 "ON e.id IN (s.supplier_id, s.customer_id) WHERE e.name ILIKE %s",
                                 (f"%{missing.split()[0]}%",)).fetchone()[0]
                assert n == 0, (missing, n)
            if cat == "jurisdiction":
                assert not any(missing.lower() in j.lower() for j in VOCAB["jurisdictions"]), missing
            if cat == "kind":
                assert not any(missing.split()[0].rstrip("s") in k for k in VOCAB["supply_kinds"]), missing
            rows.append({"id": f"{'u' if split == 'dev' else 'v'}{k:03d}", "set": split, "answerable": False,
                         "category": cat, "missing": missing, "question": q, "gold_plan": None})
        for k, (q, p) in enumerate(CONTROLS[split], 11):
            assert run(p, g) == set(), (q, run(p, g))
            rows.append({"id": f"{'u' if split == 'dev' else 'v'}{k:03d}", "set": split, "answerable": True,
                         "category": "empty_control", "missing": None, "question": q,
                         "gold_plan": p.model_dump(mode="json")})
    (EVAL / "unanswerable.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    print(f"{len(rows)} questions -> eval/unanswerable.jsonl")


if __name__ == "__main__":
    main()
