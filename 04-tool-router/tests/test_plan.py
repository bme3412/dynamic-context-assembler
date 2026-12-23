"""The plan schema: closed vocabularies, structural rules, and the JSON round trip a model's output takes."""

import json

import pytest
from pydantic import ValidationError

from router.plan import ALL, VOCAB, Plan, both, hop, plan, where


def test_round_trip_through_json():
    p = plan("NVDA", hop("suppliers"), both(plan("QCOM", hop("suppliers"))))
    assert Plan.model_validate_json(p.model_dump_json()) == p


@pytest.mark.parametrize("bad", [
    {"start": "Taiwan Semiconductor", "steps": []},                                          # not an id
    {"start": "NVDA", "steps": [{"op": "suppliers", "kind": "wafers", "only_dataset": False}]},
    {"start": "NVDA", "steps": [{"op": "vendors"}]},
    {"start": "NVDA", "steps": [{"op": "has_subsidiary_in", "jurisdiction": "Atlantis"}]},
    {"start": "NVDA", "steps": [{"op": "suppliers", "kind": None}]},                         # field missing
    {"start": "NVDA", "steps": [{"op": "competitors", "kind": "foundry"}]},                  # no kind here
    {"start": "NVDA", "steps": [{"op": "uses_supplier", "supplier": None}]},                 # empty filter
    {"start": "NVDA", "steps": [], "note": "extra"},                                         # extra field
])
def test_values_outside_the_vocabulary_are_rejected(bad):
    with pytest.raises(ValidationError):
        Plan.model_validate(bad)


def test_helpers_refuse_what_the_schema_cannot_hold():
    with pytest.raises(ValueError):
        hop("competitors", kind="foundry")
    with pytest.raises(ValueError):
        where()
    with pytest.raises(ValueError):
        where(has_subsidiary_in="China", uses_supplier="TSMC")


def test_strict_schema_has_no_python_only_rules():
    """Every rule is in the schema: strict decoding can then only produce valid plans."""
    import json

    from router.route import strict_schema
    s = json.dumps(strict_schema())
    assert "oneOf" not in s and "const" not in s and "discriminator" not in s


def test_vocabulary():
    assert len([c for c in VOCAB["companies"] if c.isupper() and len(c) <= 5]) >= 26
    assert {"TSMC", "Samsung Electronics", "NVDA"} <= set(VOCAB["companies"])
    assert {"China", "Taiwan"} <= set(VOCAB["jurisdictions"])
    assert "customer" not in VOCAB["supply_kinds"]
    assert plan(ALL).start == ALL


def test_json_schema_is_generated():
    s = json.dumps(Plan.model_json_schema())
    assert '"TSMC"' in s and '"intersect"' in s
