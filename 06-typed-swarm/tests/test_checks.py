"""Phase 2's exit check: no handoff check fires on a gold case file, and each fires on a copy broken its way.

Needs the fetched passages (data/passages.jsonl); skipped without them.
"""

import json
from pathlib import Path

import pytest

from swarm.checks import check_case
from swarm.config import PASSAGES
from swarm.state import CaseFile, Claim, Delta, Finding

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(not PASSAGES.exists(), reason="run scripts/fetch.py first")


@pytest.fixture(scope="module")
def passages():
    return {p["id"]: p for p in map(json.loads, PASSAGES.open())}


def gold(tid: str) -> CaseFile:
    return CaseFile.model_validate_json((ROOT / "tasks" / "gold" / f"{tid}.json").read_text())


def edit(case: CaseFile, i: int, **changes) -> CaseFile:
    """Replace fields of delta i."""
    h = list(case.history)
    h[i] = h[i].model_copy(update=changes)
    return case.model_copy(update={"history": h})


def checks_fired(case, passages):
    return {x.check for x in check_case(case, passages)}


def test_silent_on_every_gold_case_file(passages):
    for tid in [f"t{n:02d}" for n in range(1, 31)]:
        assert check_case(gold(tid), passages) == [], tid


def test_claim_checks(passages):
    case = gold("t07")                                      # NVIDIA dependence
    c0 = case.history[0].claims[0]
    bad = edit(case, 0, claims=[c0.model_copy(update={"quote": "NVIDIA makes its own wafers in Ohio."}),
                                *case.history[0].claims[1:]])
    assert "quote_not_in_passage" in checks_fired(bad, passages)
    bad = edit(case, 0, claims=[c0.model_copy(update={"passage_id": "nope"}), *case.history[0].claims[1:]])
    assert "unknown_passage" in checks_fired(bad, passages)
    other = next(p for p in passages.values() if p["ticker"] == "TXN" and p["form"] == "10-K")
    bad = edit(case, 0, claims=[c0.model_copy(update={"passage_id": other["id"]}), *case.history[0].claims[1:]])
    assert {"wrong_filing", "quote_not_in_passage"} <= checks_fired(bad, passages)


def test_joint_venture_is_refused(passages):
    case = gold("t07")
    jv = next(p for p in passages.values() if p["ticker"] == "NXPI" and p["form"] == "10-K"
              and "joint venture" in p["text"].lower() and "TSMC" in p["text"])
    start = jv["text"].lower().index("joint venture")
    quote = jv["text"][max(0, start - 60):start + 40]
    c = Claim(id="c99", relation="supplier_of", subject="TSMC", object="NXPI", kind="foundry", subsidiary=None,
              passage_id=jv["id"], quote=quote, supersedes=None)
    bad = edit(case, 0, claims=[*case.history[0].claims, c])
    assert "constraint_broken" in checks_fired(bad, passages)


def test_computation_checks(passages):
    case = gold("t22")                                      # NVIDIA + Qualcomm shared suppliers
    q = case.history[1].computations[0]
    assert "stale_result" in checks_fired(edit(case, 1, computations=[q.model_copy(update={"result": []})]), passages)
    assert "unknown_id" in checks_fired(
        edit(case, 1, computations=[q.model_copy(update={"uses_claims": ["c999"]})]), passages)
    assert "stale_result" in checks_fired(
        edit(case, 1, computations=[q.model_copy(update={"sql": "SELECT nope FROM claims"})]), passages)


def test_finding_checks(passages):
    case = gold("t07")
    fs = case.history[2].findings
    peers = next(f for f in fs if f.measure == "foundry_peers")
    added = peers.model_copy(update={"companies": [*peers.companies, "TSMC"]})
    fired = checks_fired(edit(case, 2, findings=[f for f in fs if f is not peers] + [added]), passages)
    assert {"unsupported_finding", "constraint_broken"} <= fired
    geo = gold("t28")                                       # NVIDIA rival geography
    gf = geo.history[2].findings
    count = next(f for f in gf if f.measure == "subsidiary_count")
    wrong = count.model_copy(update={"count": count.count + 7})
    assert "unsupported_finding" in checks_fired(
        edit(geo, 2, findings=[f for f in gf if f is not count] + [wrong]), passages)
    japan = Finding(measure="rivals_with_subsidiaries", subject=None, jurisdiction="Japan", statement="s",
                    companies=[], count=None, supported_by=[gf[0].supported_by[0]])
    assert "constraint_broken" in checks_fired(edit(geo, 2, findings=[*gf, japan]), passages)
    ghost = gf[0].model_copy(update={"supported_by": ["q99"]})
    assert "unknown_id" in checks_fired(edit(geo, 2, findings=[ghost, *gf[1:]]), passages)


def test_verdict_target_must_exist(passages):
    from swarm.state import Verdict
    case = gold("t22")
    bad = case.merge(Delta(agent="reviewer", round=2, verdicts=[Verdict(target="c999", status="wrong", reason="r",
                                                                         fix=None)]))
    assert "unknown_id" in checks_fired(bad, passages)
