"""Entity resolution rules."""

from graphrag.resolve import (
    CompanyIndex,
    Mention,
    company_key,
    looks_like_org,
    names_compatible,
    person_tokens,
    resolve_people,
    strict_key,
    unlisted_key,
)

CORPUS = {"AVGO": {"cik": "1730168", "name": "Broadcom Inc."}, "ON": {"cik": "1097864", "name": "ON SEMICONDUCTOR CORP"},
          "KLAC": {"cik": "319201", "name": "KLA CORP"}, "QCOM": {"cik": "804328", "name": "QUALCOMM INC/DE"}}
EDGAR = [{"cik": 1049521, "ticker": "HPE", "title": "Hewlett Packard Enterprise Co"}]
IDX = CompanyIndex(CORPUS, EDGAR)


def test_company_names_resolve_to_filers():
    assert company_key(IDX, "KLA Corporation") == "company:319201"
    assert company_key(IDX, "onsemi") == "company:1097864"
    assert company_key(IDX, "Qualcomm Incorporated") == "company:804328"
    assert company_key(IDX, "Hewlett Packard Enterprise Company") == "company:1049521"
    assert company_key(IDX, "Qualcomm") == "company:804328"


def test_prefix_resolves_only_shorter_mentions():
    idx = CompanyIndex({"MTSI": {"cik": "1493594", "name": "MACOM Technology Solutions Holdings, Inc."},
                        "AMAT": {"cik": "6951", "name": "APPLIED MATERIALS INC /DE"}}, [])
    assert company_key(idx, "MACOM Technology Solutions") == "company:1493594"
    assert company_key(idx, "Applied Materials Japan, Inc.", parent="company:6951").startswith("company:name:")


def test_subsidiary_with_its_own_suffix_stays_separate():
    avgo = "company:1730168"
    assert company_key(IDX, "Broadcom Corporation", parent=avgo) == "company:name:broadcom corporation"
    assert company_key(IDX, "Broadcom Inc.") == avgo


def test_unknown_company_gets_a_name_key():
    assert company_key(IDX, "Planet Labs PBC") == "company:name:planet labs pbc"
    assert strict_key("KLA CORP") == strict_key("KLA Corporation")


def test_person_tokens():
    assert person_tokens("Dr. Lisa T. Su") == (["lisa", "t"], ["su"])
    assert person_tokens("Aart J. de Geus") == (["aart", "j"], ["de", "geus"])
    assert person_tokens("Mr. Wallace") == ([], ["wallace"])
    assert person_tokens("Richard C. Puccio, Jr.") == (["richard", "c"], ["puccio"])
    assert person_tokens("Henry Samueli, Ph.D.") == (["henry"], ["samueli"])
    assert person_tokens('Andrew "Drew" C. Henry') == (["andrew", "c"], ["henry"])


def test_given_names():
    assert names_compatible(["j", "robert"], ["james", "robert"])
    assert names_compatible(["jen", "hsun"], ["jensen"]) is True     # prefix
    assert not names_compatible(["mark"], ["matthew"])
    assert not names_compatible(["mark", "d"], ["mark", "j"])


def test_org_in_person_slot():
    assert looks_like_org("Emerson Electric Co.")
    assert looks_like_org("Messrs. Deitrich, El-Khoury, Kiddoo, Mascarenas and Waters")
    assert not looks_like_org("Richard C. Puccio, Jr.")


def test_people_cluster():
    ms = [Mention("Richard P. Wallace", "KLAC", set()), Mention("Mr. Wallace", "KLAC", set()),
          Mention("Rick Wallace", "MRVL", set()), Mention("Mark Murphy", "MU", set()),
          Mention("Matthew J. Murphy", "MRVL", set()), Mention("Mr. Murphy", "MRVL", set())]
    c = resolve_people(ms)
    assert c[0] == c[1]                 # surname only, one Wallace in KLA's documents
    assert c[0] == c[2]                 # 'Rick' = 'Richard' by the nickname table
    assert c[3] != c[4] and c[5] == c[4]


def test_no_merge_through_a_bridge():
    ms = [Mention("Gregory D. Smith", "TER", set()), Mention("Gregory Smith", "TER", set()),
          Mention("Gregory S. Smith", "INTC", set())]
    c = resolve_people(ms)
    assert c[0] != c[2]


def test_honorific_compound_surname_and_degree():
    ms = [Mention("April Miller Boise", "INTC", set()), Mention("Ms. Miller Boise", "INTC", set()),
          Mention("Henry Samueli, Ph.D.", "AVGO", set()), Mention("Dr. Samueli", "AVGO", set()),
          Mention("Bill Betz", "NXPI", set()), Mention("William Betz", "NXPI", set())]
    c = resolve_people(ms)
    assert c[0] == c[1] and c[2] == c[3] and c[4] == c[5]


def test_every_trailing_suffix_is_spelled_one_way():
    # EDGAR's 'CO LTD' and the 10-K's 'Company Limited' must meet; only the trailing run is touched.
    assert strict_key("TAIWAN SEMICONDUCTOR MANUFACTURING CO LTD") == strict_key(
        "Taiwan Semiconductor Manufacturing Company Limited")
    assert strict_key("Samsung Electronics Co., Ltd.") == "samsung electronics company limited"
    assert strict_key("Co-Diagnostics Inc") == "co diagnostics inc"


def test_supplier_spellings_resolve_to_one_listed_company():
    idx = CompanyIndex(CORPUS, [{"cik": 1046179, "ticker": "TSM", "title": "TAIWAN SEMICONDUCTOR MANUFACTURING CO LTD"}])
    for name in ("Taiwan Semiconductor Manufacturing Company Limited", "Taiwan Semiconductor Manufacturing Company",
                 "Taiwan Semiconductor Manufacturing", "TSMC", "Taiwan Semiconductor Manufacturing Company (TSMC)"):
        assert company_key(idx, name) == "company:1046179", name


def test_parenthesised_short_form_is_not_used_for_subsidiaries():
    lrcx = "company:707549"
    idx = CompanyIndex({"LRCX": {"cik": "707549", "name": "LAM RESEARCH CORP"}}, [])
    assert company_key(idx, "Lam Research (Shanghai) Co., Ltd", parent=lrcx).startswith("company:name:")


def test_unlisted_spellings_merge():
    assert unlisted_key("Samsung Electronics Co., Ltd.") == unlisted_key("Samsung Electronics") \
        == unlisted_key("Samsung") == "company:name:samsung electronics"
    assert unlisted_key("Siliconware Precision Industries Ltd.") == unlisted_key("Siliconware Precision Industries")
    assert unlisted_key("Foxconn Technology Group") == unlisted_key("Hon Hai Precision Industry Co., Ltd.")
    assert unlisted_key("Seiko Epson") != unlisted_key("Samsung")


def test_bare_ticker_must_be_the_company_name_outside_the_corpus():
    idx = CompanyIndex(CORPUS, [{"cik": 1, "ticker": "GF", "title": "NEW GERMANY FUND INC"},
                                {"cik": 937966, "ticker": "ASML", "title": "ASML HOLDING NV"}])
    assert company_key(idx, "GF").startswith("company:name:")   # never the New Germany Fund
    assert company_key(idx, "ASML") == "company:937966"
    gfs = CompanyIndex(CORPUS, [{"cik": 1709048, "ticker": "GFS", "title": "GLOBALFOUNDRIES Inc."}])
    assert company_key(gfs, "GF") == "company:1709048"          # the brand alias, when GFS is listed
    assert company_key(idx, "KLAC") == "company:319201"
