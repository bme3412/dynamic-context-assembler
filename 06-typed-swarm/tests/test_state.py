"""The typed state, the Coder's database and the scorer, offline."""

import json
import sqlite3
from pathlib import Path

import pytest
from pydantic import ValidationError

from swarm import db
from swarm.score import score
from swarm.state import CaseFile, Claim, Delta, Finding, NotFound, Task

TASK = Task(id="t00", split="dev", brief="shared_suppliers", companies=["NVDA", "AMD"], question="?", constraints=[])


def claim(i, subject, obj, kind=None, supersedes=None):
    return Claim(id=i, relation="supplier_of", subject=subject, object=obj, kind=kind, subsidiary=None,
                 passage_id="p", quote="q", supersedes=supersedes)


def test_closed_lists_and_not_found():
    with pytest.raises(ValidationError):
        claim("c1", "Taiwan Semiconductor", "NVDA")
    c = claim("c1", NotFound(not_found="Rapidus"), "NVDA")
    assert c.subject.not_found == "Rapidus"
    with pytest.raises(ValidationError):
        Claim(id="c2", relation="competes_with", subject="NVDA", object="AMD", kind="foundry", subsidiary=None,
              passage_id="p", quote="q", supersedes=None)


def test_merge_is_append_only_and_supersede_replaces():
    case = CaseFile(task=TASK).merge(Delta(agent="researcher", round=1, claims=[claim("c1", "TSMC", "NVDA")]))
    with pytest.raises(ValueError):
        case.merge(Delta(agent="researcher", round=1, claims=[claim("c1", "TSMC", "AMD")]))
    with pytest.raises(ValueError):
        case.merge(Delta(agent="researcher", round=2, claims=[claim("c2", "TSMC", "AMD", supersedes="c9")]))
    case = case.merge(Delta(agent="researcher", round=2, claims=[claim("c2", "Samsung Electronics", "NVDA",
                                                                        supersedes="c1")]))
    assert [c.id for c in case.claims] == ["c2"]
    assert len(case.history) == 2                     # the replaced claim is still in the history


def test_database_is_read_only_and_select_only(tmp_path: Path):
    case = CaseFile(task=TASK).merge(Delta(agent="researcher", round=1, claims=[
        claim("c1", "TSMC", "NVDA", "foundry"), claim("c2", "TSMC", "AMD", "foundry"),
        claim("c3", NotFound(not_found="Rapidus"), "AMD")]))
    path = db.build(case, tmp_path / "c.sqlite")
    rows = db.query(path, "SELECT p.subject AS s FROM claims p JOIN claims q ON q.subject = p.subject "
                          "WHERE p.object = 'NVDA' AND q.object = 'AMD'")
    assert rows == [{"s": "TSMC"}]
    assert db.query(path, "SELECT subject FROM claims WHERE id = 'c3'") == [{"subject": "?Rapidus"}]
    with pytest.raises(ValueError):
        db.query(path, "DELETE FROM claims")
    with pytest.raises(sqlite3.OperationalError):          # read-only connection
        db.query(path, "WITH x AS (SELECT 1) INSERT INTO claims (id) SELECT 1")


def test_score():
    key = [{"measure": "shared_suppliers", "subject": None, "jurisdiction": None, "companies": ["TSMC", "ASE"]}]
    f = Finding(measure="shared_suppliers", subject=None, jurisdiction=None, statement="s", companies=["TSMC"],
                count=None, supported_by=["q1"])
    assert score([f], key)["score"] == pytest.approx(2 / 3)
    extra = Finding(measure="suppliers", subject=None, jurisdiction=None, statement="s", companies=["TSMC"],
                    count=None, supported_by=["q1"])
    assert score([f, extra], key)["score"] == pytest.approx(1 / 3)
    with pytest.raises(ValidationError):
        Finding(measure="suppliers", subject=None, jurisdiction=None, statement="s", companies=[], count=None,
                supported_by=[])


def test_every_gold_case_file_scores_one():
    root = Path(__file__).resolve().parents[1] / "tasks"
    keys = {k["id"]: k["key"] for k in map(json.loads, (root / "keys.jsonl").open())}
    assert len(keys) == 30
    for tid, key in keys.items():
        case = CaseFile.model_validate_json((root / "gold" / f"{tid}.json").read_text())
        assert score(case.findings, key)["score"] == 1.0, tid


def test_first_json_recovers_a_complete_answer():
    from swarm.llm import first_json
    assert first_json('{"claims": []}\n{"claims"') == ('{"claims": []}', True)
    assert first_json('{"a": 1}') == ('{"a": 1}', False)
    assert first_json('not json')[1] is False


def test_salvage_items_from_a_cut_off_answer():
    from swarm.llm import salvage_items
    cut = '{"claims": [{"a": 1}, {"a": 2}, {"a": 1}, {"a": 3, "b": "unfinish'
    assert salvage_items(cut, "claims") == [{"a": 1}, {"a": 2}, {"a": 1}]
    assert salvage_items('{"other": []}', "claims") == []
