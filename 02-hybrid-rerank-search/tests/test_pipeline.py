from hybrid_search.config import Settings
from hybrid_search.lexical import BM25Retriever
from hybrid_search.pipeline import SearchStack
from hybrid_search.types import Document, Hit

DOCS = {
    "1": Document("1", "Aspirin and heart attacks", "Low-dose aspirin reduces myocardial infarction risk."),
    "2": Document("2", "Statins", "Statins lower LDL cholesterol in adults."),
    "3": Document("3", "Vitamin D", "Vitamin D supplementation and bone density in the elderly."),
}
SETTINGS = Settings(candidates=10, rerank_depth=2)


class FixedRetriever:
    def __init__(self, name, ids):
        self.name, self.ids = name, ids

    def search(self, query, k):
        return [Hit(d, 1.0 / (i + 1)) for i, d in enumerate(self.ids[:k])]


class ReverseReranker:
    """Reverses whatever it is given, so the test can see exactly what it touched."""

    def __init__(self):
        self.seen = []

    def rerank(self, query, candidates, docs):
        self.seen = [h.doc_id for h in candidates]
        return [Hit(h.doc_id, float(i)) for i, h in enumerate(reversed(candidates))]


def test_single_retriever_skips_fusion():
    trace = SearchStack([FixedRetriever("a", ["1", "2"])], DOCS, settings=SETTINGS).search("q")
    assert "fusion" not in trace.stages
    assert [h.doc_id for h in trace.final] == ["1", "2"]


def test_hybrid_fuses_then_reranks_only_the_head():
    rr = ReverseReranker()
    stack = SearchStack(
        [FixedRetriever("lex", ["1", "2", "3"]), FixedRetriever("dense", ["2", "1", "3"])],
        DOCS, rr, SETTINGS,
    )
    trace = stack.search("q", k=3)
    assert set(trace.stages) == {"lex", "dense", "fusion", "rerank"}
    assert len(rr.seen) == 2  # rerank_depth
    # Head reversed by the reranker, tail ("3") kept in fused order after it.
    assert [h.doc_id for h in trace.final] == list(reversed(rr.seen)) + ["3"]
    assert set(trace.timings_ms) == {"lex", "dense", "fusion", "rerank"}
    assert stack.name == "rrf(lex+dense) → rerank@2"


def test_bm25_finds_the_rare_term():
    bm25 = BM25Retriever(list(DOCS.values()))
    assert bm25.search("myocardial infarction", 3)[0].doc_id == "1"
    assert bm25.search("statin cholesterol", 3)[0].doc_id == "2"
    assert bm25.search("the of and", 3) == []
