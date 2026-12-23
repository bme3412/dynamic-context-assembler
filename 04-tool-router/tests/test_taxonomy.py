"""Error labels on plans the model actually wrote in the dev runs."""

from router.plan import ALL, both, hop, plan, where
from router.taxonomy import label


def row(got, gold, *, valid=True, correct=False, f1=0.0):
    return {"valid": valid, "call_correct": correct, "f1": f1,
            "plan": got.model_dump(mode="json") if got else None, "gold_plan": gold.model_dump(mode="json")}


GOLD_SUPPLIERS = plan("NVDA", hop("suppliers"))


def test_invalid_right_and_graph_gap():
    assert label(row(None, GOLD_SUPPLIERS, valid=False)) == "invalid"
    assert label(row(GOLD_SUPPLIERS, GOLD_SUPPLIERS, correct=True, f1=1.0)) == "right"
    assert label(row(GOLD_SUPPLIERS, GOLD_SUPPLIERS, correct=True, f1=0.9)) == "graph_gap"


def test_list_as_chain():
    chain = plan("NVDA", hop("suppliers"), hop("suppliers", kind="foundry"), hop("suppliers", kind="memory"))
    assert label(row(chain, GOLD_SUPPLIERS)) == "list_as_chain"
    # seen with reasoning first: no every-kind step, one step per kind
    kinds_only = plan("QCOM", hop("suppliers", kind="foundry", only_dataset=True), hop("suppliers", kind="memory"))
    assert label(row(kinds_only, plan("QCOM", hop("suppliers")))) == "list_as_chain"
    gold = plan("NXPI", hop("customers"))
    inter = plan("NXPI", hop("customers"), both(plan("NXPI", hop("customers", kind="distributor"))))
    assert label(row(inter, gold)) == "list_as_chain"


def test_wrong_argument_entity_direction():
    gold = plan("NVDA", hop("suppliers"), both(plan("NVDA", hop("competitors"), hop("suppliers"))))
    got = plan("NVDA", hop("suppliers", only_dataset=True),
               both(plan("NVDA", hop("competitors"), hop("suppliers", only_dataset=True))))
    assert label(row(got, gold)) == "wrong_argument"
    assert label(row(plan("AMD", hop("suppliers")), GOLD_SUPPLIERS)) == "wrong_entity"
    gold = plan("TSMC", hop("suppliers", only_dataset=True))
    assert label(row(plan("TSMC", hop("customers", only_dataset=True)), gold)) == "wrong_direction"


def test_shapes():
    gold = plan("NVDA", hop("suppliers", kind="foundry"), hop("suppliers", only_dataset=True))
    got = plan("NVDA", hop("customers", kind="foundry", only_dataset=True), hop("competitors"))
    assert label(row(got, gold)) == "wrong_shape"
    gold = plan("NVDA", hop("competitors"), where(has_subsidiary_in="China"))
    assert label(row(plan("NVDA", hop("competitors")), gold)) == "missing_step"
    assert label(row(plan(ALL, where(has_subsidiary_in="China")), plan(ALL))) == "extra_step"
