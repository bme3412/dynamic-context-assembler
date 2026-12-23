"""Level 4's checks: silent on every gold plan, and they catch the errors seen on dev."""

import json

import pytest

from router.config import EVAL, SETS
from router.gold_plan import gold_plan
from router.graph import Graph
from router.plan import both, hop, plan
from router.validators import _structural, check

QUESTIONS = [json.loads(x) for f in SETS.values() for x in (EVAL / f).open()]


@pytest.mark.parametrize("q", QUESTIONS, ids=[q["id"] for q in QUESTIONS])
def test_no_structural_check_fires_on_a_gold_plan(q):
    assert _structural(gold_plan(q)) == []


def test_chained_kind():
    chain = plan("NVDA", hop("suppliers"), hop("suppliers", kind="foundry"))
    assert [i.check for i in _structural(chain)] == ["chained_kind"]
    # a kind *before* a second hop is the foundry template, not a chain
    assert _structural(plan("NVDA", hop("suppliers", kind="foundry"), hop("suppliers", only_dataset=True))) == []
    nested = plan("NVDA", hop("suppliers"), both(plan("AMD", hop("customers"), hop("customers", kind="memory"))))
    assert [i.check for i in _structural(nested)] == ["chained_kind"]


def test_intersects():
    narrow = plan("NXPI", hop("customers"), both(plan("NXPI", hop("customers", kind="distributor"))))
    assert [i.check for i in _structural(narrow)] == ["narrowing_intersect"]
    same = plan("NXPI", hop("customers"), both(plan("NXPI", hop("customers"))))
    assert [i.check for i in _structural(same)] == ["redundant_intersect"]


def test_empty_step_is_soft():
    g = Graph(dataset=frozenset({"NVDA"}))
    g.add_supply("TSMC", "NVDA", "foundry")
    issues = check(plan("NVDA", hop("customers")), g)
    assert [(i.check, i.hard) for i in issues] == [("empty_step", False)]
    assert "direction" in issues[0].message
    assert check(plan("NVDA", hop("suppliers")), g) == []
