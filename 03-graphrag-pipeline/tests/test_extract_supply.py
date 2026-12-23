"""The code rules on supply links."""

from graphrag.extract_supply import as_relations, in_evidence, is_named


def link(s, c, ev, kind="customer"):
    return {"supplier": s, "customer": c, "kind": kind, "evidence": ev}


def test_descriptions_are_not_names():
    for n in ("one direct customer", "a limited number of large customers", "another direct customer", "partners"):
        assert not is_named(n), n
    for n in ("Customer A", "TSMC", "Samsung Electronics Co., Ltd.", "SK hynix Inc."):
        assert is_named(n), n


def test_the_other_company_must_be_in_the_evidence():
    # A known limit: only the first word is checked, so an invented name that starts with a word of the
    # sentence passes ('AIB Data Centers Inc.' from 'AIB manufacturers').
    ev = "We offer component-level graphics and chipset products to AIB manufacturers who in turn build boards."
    assert in_evidence(link("ADVANCED MICRO DEVICES INC", "AIB Data Centers Inc.", ev), "ADVANCED MICRO DEVICES INC")
    ev = "Large public cloud service providers purchase a substantial portion of our data center products."
    assert not in_evidence(link("ADVANCED MICRO DEVICES INC", "Customer A", ev), "ADVANCED MICRO DEVICES INC")
    ev = "In fiscal 2026, revenues from Apple and Samsung each comprised 10% or more of our consolidated revenues."
    assert in_evidence(link("QUALCOMM INC/DE", "Samsung Electronics Company, Ltd.", ev), "QUALCOMM INC/DE")
    ev = "We utilize foundries, such as Taiwan Semiconductor Manufacturing Company Limited, or TSMC"
    assert in_evidence(link("TSMC", "NVIDIA CORP", ev, "foundry"), "NVIDIA CORP")


def test_as_relations_keeps_only_named_grounded_links():
    rec = {"links": [link("LAM RESEARCH CORP", "Micron Technology, Inc.", "customers included Micron Technology, Inc."),
                     link("LAM RESEARCH CORP", "a limited number of large customers", "Sales to a limited number")]}
    rels = as_relations(rec, "LAM RESEARCH CORP")
    assert [r["tail"] for r in rels] == ["Micron Technology, Inc."] and rels[0]["relation"] == "SUPPLIER_OF"
