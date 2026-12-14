"""The assembler's guarantees, checked on generated inputs. No dataset needed."""

from hypothesis import given, settings
from hypothesis import strategies as st

from context_assembler import Item, Stage, assemble, knapsack

items = st.lists(
    st.builds(lambda n, score, blocked: (n, score, blocked),
              st.integers(1, 6000), st.floats(0, 30), st.sampled_from(["", "", "", "Excluded"])),
    max_size=40,
)


def _stage(raw, strategy, pin_every):
    built = [Item(id=f"d{i}", cat="doc", name=f"doc {i}", n=n, score=score, blocked=blocked)
             for i, (n, score, blocked) in enumerate(raw)]
    pinned = {item.id for i, item in enumerate(built) if pin_every and i % pin_every == 0}
    return Stage(items=built, strategy=strategy, pinned=pinned)


@settings(max_examples=300, deadline=None)
@given(raw=items, budget=st.integers(64, 20000), reserve=st.integers(16, 4096),
       strategy=st.sampled_from(["order", "bm25", "density", "knap"]), pin_every=st.integers(0, 5))
def test_never_exceeds_budget(raw, budget, reserve, strategy, pin_every):
    required = [Item(id="p0", cat="prompt", name="system", n=85),
                Item(id="p3", cat="reply", name="reply", n=reserve)]
    result = assemble(budget, required, [_stage(raw, strategy, pin_every)])
    assert result.used <= budget
    assert result.used == sum(d.n for d in result.decisions if d.keep)
    assert len(result.decisions) == len(required) + len(raw)          # every item gets a decision
    assert all(d.reason for d in result.decisions)
    if result.failed:
        assert not any(d.keep for d in result.decisions)               # nothing is quietly cut
    else:
        assert all(d.keep for d in result.decisions if d.fixed)        # required content survives
    assert not any(d.keep for d in result.decisions if d.blocked)


def test_required_content_that_cannot_fit_fails():
    result = assemble(100, [Item(id="p0", cat="prompt", name="system", n=101)], [])
    assert result.failed and result.used == 0


@settings(max_examples=200, deadline=None)
@given(raw=st.lists(st.tuples(st.integers(1, 3000), st.floats(0.1, 30)), max_size=14),
       capacity=st.integers(0, 9000))
def test_knapsack_fits_and_beats_greedy_or_ties(raw, capacity):
    weights, values = [w for w, _ in raw], [v for _, v in raw]
    chosen = knapsack(weights, values, capacity)
    assert sum(weights[i] for i in chosen) <= capacity
    # With capacity under the bucketing threshold the table is exact, so greedy can never win.
    if capacity <= 2048:
        left, greedy = capacity, 0.0
        for i in sorted(range(len(raw)), key=lambda i: -values[i]):
            if weights[i] <= left:
                left -= weights[i]
                greedy += values[i]
        assert sum(values[i] for i in chosen) >= greedy - 1e-9
