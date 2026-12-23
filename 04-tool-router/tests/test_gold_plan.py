"""Every question's gold_path translates into a plan, and the parameters come out in order."""

import json

import pytest

from router.config import EVAL, SETS
from router.gold_plan import gold_plan, params

QUESTIONS = [json.loads(x) for f in SETS.values() for x in (EVAL / f).open()]


def test_params():
    assert params("(NVDA)-[:COMPETES_WITH]->(c)<-[:SUPPLIER_OF]-(TSMC)") == (["NVDA", "TSMC"], [])
    assert params("(c)<-[:SUBSIDIARY_OF]-(s {China}), (c)<-[:SUBSIDIARY_OF]-(s {Taiwan})") == ([], ["China", "Taiwan"])
    assert params("(x)-[:SUPPLIER_OF]->(f)-[:SUPPLIER_OF {foundry}]->(NVDA), x in corpus") == (["NVDA"], [])
    assert params("(Samsung Electronics)-[:SUPPLIER_OF]->(c), c in corpus") == (["Samsung Electronics"], [])


@pytest.mark.parametrize("q", QUESTIONS, ids=[q["id"] for q in QUESTIONS])
def test_every_question_has_a_valid_gold_plan(q):
    gold_plan(q)          # validates against the closed vocabularies


def test_all_53():
    assert len(QUESTIONS) == 53
