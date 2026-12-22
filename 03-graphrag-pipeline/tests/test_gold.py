"""Gold-table parsers: Form 3/4 XML, owner names, Exhibit 21 tables and jurisdictions."""

import pytest

from graphrag.gold import (
    display_name,
    normalize_jurisdiction,
    parse_exhibit21,
    parse_ownership_xml,
    title_roles,
)

FORM4 = b"""<?xml version="1.0"?>
<ownershipDocument>
  <documentType>4</documentType>
  <periodOfReport>2026-06-25</periodOfReport>
  <issuer><issuerCik>0000002488</issuerCik><issuerName>ADVANCED MICRO DEVICES INC</issuerName>
    <issuerTradingSymbol>amd</issuerTradingSymbol></issuer>
  <reportingOwner>
    <reportingOwnerId><rptOwnerCik>0001234567</rptOwnerCik><rptOwnerName>Su  Lisa T</rptOwnerName></reportingOwnerId>
    <reportingOwnerRelationship><isDirector>1</isDirector><isOfficer>true</isOfficer>
      <officerTitle>Chair &amp; CEO</officerTitle></reportingOwnerRelationship>
  </reportingOwner>
  <reportingOwner>
    <reportingOwnerId><rptOwnerCik>0007654321</rptOwnerCik><rptOwnerName>SOME FUND LP</rptOwnerName></reportingOwnerId>
    <reportingOwnerRelationship><isTenPercentOwner>1</isTenPercentOwner></reportingOwnerRelationship>
  </reportingOwner>
</ownershipDocument>"""


def test_form4_keeps_directors_and_officers_only():
    [role] = parse_ownership_xml(FORM4, "acc-1", "4")
    assert role.owner_cik == "1234567" and role.issuer_cik == "2488" and role.issuer_ticker == "AMD"
    assert role.is_director and role.is_officer
    assert role.officer_title == "Chair & CEO"
    assert role.owner_name_raw == "Su Lisa T"
    assert role.period == "2026-06-25"


def test_form4_drops_organizations_flagged_as_directors():
    xml = FORM4.replace(b"<rptOwnerCik>0001234567</rptOwnerCik><rptOwnerName>Su  Lisa T</rptOwnerName>",
                        b"<rptOwnerCik>0000002488</rptOwnerCik><rptOwnerName>ADVANCED MICRO DEVICES INC</rptOwnerName>")
    assert parse_ownership_xml(xml) == []


@pytest.mark.parametrize("raw,expected", [
    ("HUANG JEN HSUN", "Jen Hsun Huang"),
    ("Su Lisa T", "Lisa T Su"),
    ("SMITH JOHN A JR", "John A Smith Jr"),
    ("Madonna", "Madonna"),
    ("DE GEUS AART", "Aart de Geus"),
    ("VAN ISSUM GREGOR", "Gregor van Issum"),
    ("BALOW FRANK ANTHONY III", "Frank Anthony Balow III"),
    ("EL-KHOURY HASSANE", "Hassane El-Khoury"),
])
def test_display_name_reorders_last_first(raw, expected):
    assert display_name(raw) == expected


def test_title_roles():
    assert title_roles("Chair, President & CEO") == {"CEO"}
    assert title_roles("EVP, CFO & COO") == {"CFO"}
    assert title_roles("Chief Financial Officer") == {"CFO"}
    assert title_roles("Principal Accounting Officer") == set()


EX21 = """<table>
<tr><td>Name</td><td>Jurisdiction of Incorporation</td></tr>
<tr><td>Domestic Subsidiaries</td><td></td></tr>
<tr><td>1.</td><td>Xilinx, Inc. (1)</td><td>Delaware, U.S.</td></tr>
<tr><td>Datang NXP Semiconductors Co., Ltd</td><td>45.41%</td><td>People&#8217;s Republic of China</td></tr>
<tr><td>MPS Japan K.K.</td><td></td></tr>
<tr><td>Advanced Micro Devices, Inc.</td><td>Delaware</td></tr>
<tr><td>(1)</td><td>100% owned by Xilinx, Inc.</td></tr>
</table>"""


def test_exhibit21_table():
    pairs = parse_exhibit21(EX21, registrant="ADVANCED MICRO DEVICES INC")
    assert pairs == [
        ("Xilinx, Inc", "Delaware, U.S"),
        ("Datang NXP Semiconductors Co., Ltd", "People’s Republic of China"),
        ("MPS Japan K.K", ""),
    ]


def test_exhibit21_registrant_filter_keeps_other_suffixes():
    doc = "<table><tr><td>Broadcom Corporation</td><td>California</td></tr>" \
          "<tr><td>Broadcom Inc.</td><td>Delaware</td></tr><tr><td>Broadcom Ltd</td><td>UK</td></tr></table>"
    assert [p[0] for p in parse_exhibit21(doc, registrant="Broadcom Inc.")] == ["Broadcom Corporation", "Broadcom Ltd"]


def test_exhibit21_hidden_text_fallback():
    doc = "<div><font>Country of incorporation  Name legal entity   Austria   NXP Semiconductors Austria GmbH   " \
          "China   Datang NXP Semiconductors Co., Ltd (45.41%)*   Netherlands  NXP B.V.  </font></div>"
    assert parse_exhibit21(doc) == [("NXP Semiconductors Austria GmbH", "Austria"),
                                    ("Datang NXP Semiconductors Co., Ltd", "China"), ("NXP B.V", "Netherlands")]


@pytest.mark.parametrize("raw,expected", [
    ("Delaware, U.S.", "Delaware"), ("{Delaware}", "Delaware"), ("Delaware (U.S.A.)", "Delaware"),
    ("USA (Delaware)", "Delaware"), ("California, United States", "California"), ("P.R. China", "China"),
    ("People’s Republic of China", "China"), ("U.S.A.", "United States"), ("The Netherlands", "Netherlands"),
    ("Nova Scotia, Canada", "Nova Scotia"), ("Israel", "Israel"),
])
def test_normalize_jurisdiction(raw, expected):
    assert normalize_jurisdiction(raw) == expected
