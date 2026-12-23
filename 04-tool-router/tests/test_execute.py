"""The executor on a small hand-made graph."""

from router.execute import run
from router.graph import Graph
from router.plan import ALL, both, hop, plan, where


def small() -> Graph:
    g = Graph(dataset=frozenset({"NVDA", "AMD", "INTC", "QCOM"}))
    g.add_supply("TSMC", "NVDA", "foundry")
    g.add_supply("TSMC", "AMD", "foundry")
    g.add_supply("Samsung Electronics", "QCOM", "foundry")
    g.add_supply("Samsung Electronics", "QCOM", "memory")
    g.add_supply("SK hynix", "NVDA", "memory")
    g.add_supply("NVDA", "Apple", "customer")
    g.add_supply("AMD", "TSMC", "customer")          # AMD names TSMC as a customer (made up, for the test)
    g.competitors["NVDA"] |= {"AMD", "INTC", "QCOM"}
    g.subs_in["China"] |= {"AMD", "INTC"}
    g.subs_in["Taiwan"] |= {"AMD", "NVDA"}
    return g


def test_one_hop_each_way():
    g = small()
    assert run(plan("NVDA", hop("suppliers")), g) == {"TSMC", "SK hynix"}
    assert run(plan("NVDA", hop("suppliers", kind="memory")), g) == {"SK hynix"}
    assert run(plan("TSMC", hop("customers")), g) == {"NVDA", "AMD"}
    assert run(plan("NVDA", hop("customers")), g) == {"Apple"}
    assert run(plan("NVDA", hop("customers", only_dataset=True)), g) == set()


def test_filters_and_intersection():
    g = small()
    assert run(plan("NVDA", hop("competitors"), where(uses_supplier="TSMC")), g) == {"AMD"}
    assert run(plan("NVDA", hop("competitors"), where(has_subsidiary_in="China")), g) == {"AMD", "INTC"}
    assert run(plan(ALL, where(has_subsidiary_in="China"), where(has_subsidiary_in="Taiwan")), g) == {"AMD"}
    shared = plan("NVDA", hop("suppliers"), both(plan("NVDA", hop("competitors"), hop("suppliers"))))
    assert run(shared, g) == {"TSMC"}


def test_two_hops_through_a_kind():
    g = small()
    # companies in the dataset that name one of NVIDIA's foundries as a customer
    assert run(plan("NVDA", hop("suppliers", kind="foundry"), hop("suppliers", only_dataset=True)), g) == {"AMD"}


def test_unknown_start_is_empty_not_an_error():
    assert run(plan("Wistron", hop("suppliers")), small()) == set()      # in the vocabulary, no links here
