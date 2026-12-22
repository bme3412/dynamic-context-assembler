"""The evidence check accepts faithful quotes and rejects invented ones."""

from graphrag.extract import evidence_found

TEXT = """Public company directorships in last five years:
\u2022 Cadence Design Systems, Inc.
\u2022 Planet Labs PBC
The Board recommends a vote \u201cFOR\u201d the ratification of KPMG LLP."""


def test_list_item_joined_to_its_lead_in_passes():
    assert evidence_found({"evidence": "Public company directorships in last five years:\n\x1a Planet Labs PBC"}, TEXT)


def test_rewritten_quote_marks_pass():
    assert evidence_found({"evidence": 'The Board recommends a vote "FOR" the ratification of KPMG LLP.'}, TEXT)


def test_invented_quote_fails():
    assert not evidence_found({"evidence": "Ms. Brennan serves on the board of Hewlett Packard Enterprise."}, TEXT)


from graphrag.extract import grounded, usable

BIO = """KEY QUALIFICATIONS AND EXPERTISE
Ms. Johnson brings to our Board extensive executive experience in finance.
OTHER PUBLIC COMPANY BOARDS
Current: Teradyne, Inc.; Synopsys, Inc."""


def test_person_named_only_in_the_header_is_not_grounded():
    rel = {"head": "Karen M. Golz", "relation": "DIRECTOR_OF", "tail": "Teradyne, Inc.",
           "evidence": "OTHER PUBLIC COMPANY BOARDS\nCurrent: Teradyne, Inc.; Synopsys, Inc."}
    assert not grounded(rel, BIO)
    assert grounded({**rel, "head": "Mercedes Johnson"}, BIO)


def test_suffix_is_not_the_surname():
    text = "Richard C. Puccio, Jr. has served as our Executive Vice President and Chief Financial Officer."
    rel = {"head": "RICHARD C. PUCCIO, JR.", "relation": "OFFICER_OF", "tail": "Analog Devices",
           "evidence": "Richard C. Puccio, Jr. has served as our Executive Vice President and Chief Financial Officer."}
    assert grounded(rel, text)


def test_competitors_only_from_10k():
    rel = {"relation": "COMPETES_WITH"}
    assert usable(rel, "10-K") and not usable(rel, "DEF 14A")
    assert usable({"relation": "DIRECTOR_OF"}, "DEF 14A")
