"""The movie app end to end, against the prepared dataset."""

import itertools
import json
from types import SimpleNamespace

import pytest

from movies.data import DATASET

pytestmark = pytest.mark.skipif(not DATASET.exists(), reason="dataset not built")

from movies import llm, tools
from movies.pipeline import QuestionRef, Settings, build, evaluate, messages, resolve, sweep

GRID = list(itertools.product(range(9), ["order", "bm25", "density", "knap"], ["page", "passage"],
                              [300, 512, 1024, 2048, 4096, 8192, 16384], ["all", "routed", "none"]))


def test_serialized_request_stays_inside_the_budget():
    """The strict guarantee: what is actually sent, recounted, never exceeds the budget."""
    for qi, strategy, unit, budget, tool_mode in GRID:
        q = resolve(QuestionRef(index=qi))
        a = build(q, Settings(budget=budget, strategy=strategy, unit=unit, tools=tool_mode, dedupe=qi % 2 == 0))
        assert a.used <= budget
        if not a.failed:
            built = messages(q, a)
            assert built["recount"] + a.tokens("reply") <= budget, (qi, strategy, unit, budget, built)


def test_known_situations():
    terminator = resolve(QuestionRef(index=6))
    naive = build(terminator, Settings(budget=8192, strategy="order"))
    assert [d.id for d in naive.kept("doc")] == ["d0"]                       # one huge page takes it all
    misled = evaluate(terminator, build(terminator, Settings(tools="none")))
    assert misled["verdict"] == "none" and misled["risks"][0]["answer"] == "1992"
    rescued = evaluate(terminator, build(terminator, Settings(tools="routed")))
    assert rescued["verdict"] == "tool"
    oldman = resolve(QuestionRef(index=4))
    assert evaluate(oldman, build(oldman, Settings(budget=16384, tools="none")))["verdict"] == "none"
    assert build(resolve(QuestionRef(index=0)), Settings(budget=512)).failed


def test_a_new_question_retrieves_pages_and_has_no_reference():
    q = resolve(QuestionRef(text="Who won best actor for Darkest Hour?"))
    assert q.index is None and q.docs
    a = build(q, Settings())
    assert a.kept("doc") and evaluate(q, a) is None


def test_tools_answer_from_the_table():
    assert tools.get_award_winner(2021, "Best Visual Effects")["winner"].endswith("Tenet")
    assert tools.get_award_winner(2018, "Best Picture")["winner"].endswith("The Shape of Water")
    assert "Oldman" in tools.get_award_winner(2018, "Best Actor")["winner"]
    titanic = tools.get_film_awards("Titanic")["ceremonies"]
    assert [(c["year"], c["wins"]) for c in titanic] == [(1954, 1), (1998, 11)]
    assert tools.get_film_awards("The Terminator")["ceremonies"] == []
    assert "categories" in tools.get_award_winner(2021, "Best Stunt")
    assert "error" in tools.run("no_such_tool", {}) and "error" in tools.run("get_award_winner", {"year": 2021})
    assert tools.search_documents("Tenet visual effects")["results"]


def test_sweep_shape():
    result = sweep(Settings(unit="passage"))
    assert len(result["series"]) == 4 and result["scored"] == 5
    by_id = {s["id"]: [p["recall"] for p in s["points"]] for s in result["series"]}
    assert by_id["bm25"][-1] == 1.0 and sum(by_id["bm25"]) > sum(by_id["order"])


class FakeClient:
    """Plays an OpenAI client: asks for one tool call, then answers."""

    def __init__(self, tool_call):
        self.requests, self.tool_call = [], tool_call
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def create(self, **kwargs):
        self.requests.append(kwargs)
        first = len(self.requests) == 1
        calls = [SimpleNamespace(id="call_1", function=SimpleNamespace(
            name=self.tool_call[0], arguments=json.dumps(self.tool_call[1])))] if first else None
        message = SimpleNamespace(content=None if first else "The Shape of Water.", tool_calls=calls)
        return SimpleNamespace(choices=[SimpleNamespace(message=message, finish_reason="tool_calls" if first else "stop")],
                               usage=SimpleNamespace(prompt_tokens=900 if first else 960, completion_tokens=20))


def test_model_loop_runs_tools_and_reports_usage():
    q = resolve(QuestionRef(index=4))
    client = FakeClient(("get_award_winner", {"year": 2018, "category": "Best Picture"}))
    result = llm.answer(q, build(q, Settings(tools="routed")), client=client)
    assert result["answer"] == "The Shape of Water." and len(result["steps"]) == 2
    call = result["steps"][0]["calls"][0]
    assert call["fits"] and call["result"]["winner"].endswith("The Shape of Water")
    assert client.requests[0]["max_completion_tokens"] == 512
    assert [t["function"]["name"] for t in client.requests[0]["tools"]] == ["get_award_winner"]
    assert client.requests[1]["messages"][-1]["role"] == "tool"


def test_oversized_tool_result_is_replaced_not_sent():
    q = resolve(QuestionRef(index=4))
    client = FakeClient(("get_category_history", {"category": "Best Picture"}))
    result = llm.answer(q, build(q, Settings(budget=1536)), client=client)
    call = result["steps"][0]["calls"][0]
    assert not call["fits"] and call["result"]["error"] == "result_too_large"


def test_api_smoke():
    from fastapi.testclient import TestClient

    from apps.api.main import app
    client = TestClient(app)
    assert len(client.get("/api/meta").json()["questions"]) == 9
    body = client.post("/api/assemble", json={"question": {"index": 0}, "settings": {"budget": 4096}}).json()
    assert body["used"] <= 4096 and body["evaluation"]["verdict"] == "docs" and len(body["compare"]) == 4
    assert client.post("/api/assemble", json={"question": {"text": "  "}}).status_code == 422
    assert client.post("/api/request", json={"question": {"index": 0}}).json()["request"]["messages"]
    assert client.get("/api/tables/awards").json()["total"] == 2487
    assert len(client.get("/api/tables/passages", params={"question": 0}).json()["rows"]) == 37
    assert client.get("/api/docs/" + body["question"]["docs"][0]).json()["passages"]


def test_explainer_figures_come_from_the_data():
    from movies.explainer import explainer
    e = explainer()
    assert e["cleaning"]["all"]["pages"] == 37 and e["passages"]["total"] == 274
    assert (e["outcome"]["results"], e["outcome"]["duplicates"]) == (45, 8)
    assert e["tools"]["noPageAnswers"] == 4 and e["tools"]["schemaTokens"] == 314
    a = e["anatomy"]
    assert a["room"] == 3166 == a["budget"] - a["reply"] - a["fixed"] - a["tools"]
    assert "".join(e["token"]["pieces"]) == e["token"]["sentence"]
    order, best = e["methods"]["methods"][0], e["methods"]["methods"][1]
    assert sum(d["keep"] for d in order["docs"]) == 1 and sum(d["keep"] for d in best["docs"]) == 2
    assert e["outcome"]["misleading"]["answer"] == "1992"
