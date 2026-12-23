"""Grading must accept the names filings use and reject near misses."""

import pytest

from graphrag.evaluate import company_matches, name_matches, person_matches, score


@pytest.mark.parametrize("pred,raw", [
    ("Jen-Hsun Huang", "HUANG JEN HSUN"), ("Lisa Su", "Su Lisa T"), ("Dr. Lisa T. Su", "Su Lisa T"),
    ("Aart de Geus", "DE GEUS AART"), ("Karl-Henrik Sundström", "Sundstrom Karl-Henrik"),
    ("Azita Saleki-Gerhardt", "Saleki-Gerhardt Azita"), ("J. Robert Anderson", "Anderson James Robert"),
    ("Enrico DiGirolamo", "Digirolomo Enrico"),
])
def test_person_matches(pred, raw):
    assert person_matches(pred, raw)


@pytest.mark.parametrize("pred,raw", [
    ("Mark Murphy", "Murphy Matthew J"), ("Lisa Su", "Sun Lisa"), ("Colette Kress", "Huang Jen Hsun"),
    ("Mark DiGirolamo", "Digirolomo Enrico"),
])
def test_person_rejects(pred, raw):
    assert not person_matches(pred, raw)


def test_nickname_falls_back_to_unique_surname_only():
    assert person_matches("Bob Bruggeworth", "Bruggeworth Robert A", allow_surname_only=True)
    assert not person_matches("Bob Bruggeworth", "Bruggeworth Robert A", allow_surname_only=False)


@pytest.mark.parametrize("pred,name,ticker", [
    ("Lam Research", "LAM RESEARCH CORP", "LRCX"), ("KLA Corporation", "KLA CORP", "KLAC"),
    ("AMD", "ADVANCED MICRO DEVICES INC", "AMD"), ("onsemi", "ON SEMICONDUCTOR CORP", "ON"),
    ("Marvell", "Marvell Technology, Inc.", "MRVL"), ("Qualcomm Incorporated", "QUALCOMM INC/DE", "QCOM"),
])
def test_company_matches(pred, name, ticker):
    assert company_matches(pred, name, ticker)


def test_company_rejects_other_company():
    assert not company_matches("Applied Materials", "LAM RESEARCH CORP", "LRCX")
    assert not company_matches("Analog Devices", "Advanced Micro Devices Inc", "AMD")


def test_names():
    assert name_matches("Innisfree M&A Incorporated", "Innisfree M&A")
    assert name_matches("Pearl Meyer & Partners, LLC", "Pearl Meyer")
    assert name_matches("Georgeson LLC", "Georgeson")
    assert not name_matches("Pay Governance", "Pearl Meyer")
    assert name_matches("ON Semiconductor Japan Ltd.", "ON Semiconductor Japan Ltd")
    assert name_matches("ON Semiconductor Japan Holdings Ltd", "ON Semiconductor Japan Ltd")  # prefix...
    assert not name_matches("ON Semiconductor Japan Holdings Ltd", "ON Semiconductor Japan Ltd", exact_only=True)


def test_exact_names_pair_first():
    q = {"answer_kind": "subsidiary", "answer": [{"id": "subsidiary:ON:a", "name": "ON Semiconductor Japan Ltd"},
                                                 {"id": "subsidiary:ON:b", "name": "ON Semiconductor Japan Holdings Ltd"}]}
    s = score(q, ["ON Semiconductor Japan Holdings Ltd.", "ON Semiconductor Japan Ltd."], {}, {})
    assert s.recall == 1.0 and s.precision == 1.0


def test_score_counts_each_gold_once():
    q = {"answer_kind": "person", "answer": [{"id": "person:1", "name": "Lisa T Su"},
                                             {"id": "person:2", "name": "Jean X. Hu"}]}
    people = {"1": "Su Lisa T", "2": "Hu Jean X"}
    s = score(q, ["Lisa Su", "Dr. Lisa Su", "Mark Papermaster"], people, {})
    assert s.matched == [("Lisa Su", "Lisa T Su")]
    assert s.false_positives == ["Dr. Lisa Su", "Mark Papermaster"]
    assert s.missed == ["Jean X. Hu"]
    assert round(s.precision, 3) == 0.333 and s.recall == 0.5


def test_organization_aliases_count():
    q = {"answer_kind": "organization",
         "answer": [{"id": "org:tsmc", "name": "Taiwan Semiconductor Manufacturing Company Limited",
                     "aliases": ["TSMC", "TSM"]},
                    {"id": "org:samsung", "name": "Samsung Electronics Co., Ltd.", "aliases": ["Samsung"]}]}
    s = score(q, ["TSMC", "SAMSUNG ELECTRONICS CO LTD", "Intel"], {}, {})
    assert len(s.matched) == 2 and s.false_positives == ["Intel"]
    assert score(q, ["TAIWAN SEMICONDUCTOR MANUFACTURING CO LTD"], {}, {}).recall == 0.5


def test_organization_answer_with_ticker_in_brackets():
    q = {"answer_kind": "organization",
         "answer": [{"id": "org:NVDA", "name": "NVIDIA Corp", "aliases": ["NVIDIA", "NVDA"]},
                    {"id": "org:QCOM", "name": "Qualcomm Inc", "aliases": ["QCOM", "Qualcomm"]}]}
    s = score(q, ["NVIDIA CORP (NVDA)", "QUALCOMM INC/DE (QCOM)", "Intel (INTC)"], {}, {})
    assert len(s.matched) == 2 and s.false_positives == ["Intel (INTC)"]
