import pytest

from hybrid_search.config import Settings
from hybrid_search.data import Dataset
from hybrid_search.service import SearchService, matched_words
from hybrid_search.types import Document, Hit

DOCS = {str(i): Document(str(i), f"Title {i}", f"Abstract about proteins binding number {i}.") for i in range(1, 6)}


class Fixed:
    def __init__(self, name, ids):
        self.name, self.ids = name, ids

    def search(self, query, k):
        return [Hit(d, 1.0 / (i + 1)) for i, d in enumerate(self.ids[:k])]


class Reverse:
    def rerank(self, query, candidates, docs):
        return [Hit(h.doc_id, float(i)) for i, h in enumerate(reversed(candidates))]


class FakeComponents:
    docs = DOCS
    bm25 = Fixed("bm25", ["1", "2", "3"])
    dense = Fixed("dense", ["3", "4", "5"])
    pg_fts = Fixed("pg_fts", ["2"])
    reranker = Reverse()


@pytest.fixture
def svc():
    ds = Dataset("toy", DOCS, {"7": "Proteins bind receptors"}, {"7": {"4": 1}})
    return SearchService(FakeComponents(), ds, Settings(candidates=5, rerank_depth=50))


def test_sample_query_gets_labels_and_per_stage_metrics(svc):
    r = svc.search({"id": "7"}, "hybrid", 10)
    assert r["query"]["relevant"] == ["4"]
    assert [s["key"] for s in r["stages"]] == ["bm25", "dense", "fusion", "rerank"]
    assert r["stages"][0]["metrics"]["recall10"] == 0.0  # bm25 never returns doc 4
    assert r["stages"][1]["metrics"]["recall10"] == 1.0
    assert "4" in r["docs"]  # relevant docs are always sent so misses can be shown
    assert r["docs"]["1"]["match"] == ["binding", "proteins"]


def test_typed_text_matching_a_sample_is_treated_as_that_sample(svc):
    assert svc.search({"text": "  proteins bind RECEPTORS "}, "bm25", 0)["query"]["id"] == "7"


def test_own_query_has_no_labels_and_no_rerank_when_depth_zero(svc):
    r = svc.search({"text": "something else"}, "dense", 0)
    assert r["query"]["id"] is None and r["query"]["relevant"] is None
    assert [s["key"] for s in r["stages"]] == ["dense"]
    assert r["stages"][0]["metrics"] is None


def test_results_are_cached(svc):
    assert svc.search({"id": "7"}, "hybrid", 10)["cached"] is False
    assert svc.search({"id": "7"}, "hybrid", 10)["cached"] is True


@pytest.mark.parametrize("args", [({"id": "nope"}, "hybrid", 10), ({"text": " "}, "hybrid", 10),
                                  ({"id": "7"}, "bogus", 10), ({"id": "7"}, "hybrid", 7)])
def test_bad_input_raises(svc, args):
    with pytest.raises(ValueError):
        svc.search(*args)


def test_heading_uses_title_or_opening_words():
    from hybrid_search.service import heading

    assert heading("A title", "Body.") == ("A title", "Body.")
    assert heading("", "Short answer.") == ("Short answer.", "")
    long = "word " * 40
    title, rest = heading("", long)
    assert title.endswith("…") and rest.startswith("…") and len(title) <= 91
    assert title[:-1].split() + rest[1:].split() == long.split()


def test_tidy_unescapes_csv_quotes():
    from hybrid_search.service import tidy

    assert tidy('"It is the one true ""free lunch"" of investing."') == 'It is the one true "free lunch" of investing.'
    assert tidy('Plain "quoted" text') == 'Plain "quoted" text'


def test_matched_words_uses_stems():
    assert matched_words("The binding of Proteins", {"protein", "bind"}) == ["binding", "proteins"]
