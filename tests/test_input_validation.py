import json
from pathlib import Path

import pytest

from src.errors import InputValidationError
from src.input_validation import REQUIRED, validate_input

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


@pytest.fixture
def valid():
    return json.loads((EXAMPLES / "input_valid.json").read_text(encoding="utf-8"))


def reasons(record):
    with pytest.raises(InputValidationError) as exc:
        validate_input(record)
    return exc.value.details


def test_valid_example_passes(valid):
    clean = validate_input(valid)
    assert clean["request_id"] == valid["request_id"]


def test_invalid_example_is_rejected():
    record = json.loads((EXAMPLES / "input_invalid.json").read_text(encoding="utf-8"))
    assert reasons(record)


@pytest.mark.parametrize("field", REQUIRED)
def test_missing_required_field_is_rejected(valid, field):
    del valid[field]
    assert any(field in r for r in reasons(valid))


def test_wrong_type_is_rejected(valid):
    valid["evidence"]["gmv_aret_annual_m"] = "eighteen"
    assert any("gmv_aret_annual_m" in r for r in reasons(valid))


def test_boolean_is_not_a_number(valid):
    valid["evidence"]["pcii_annual_m"] = True
    assert any("pcii_annual_m" in r for r in reasons(valid))


def test_negative_amount_is_rejected(valid):
    valid["evidence"]["gmv_aret_annual_m"] = -5
    assert any("gmv_aret_annual_m" in r for r in reasons(valid))


def test_amount_without_currency_is_rejected(valid):
    valid["evidence"]["gmv_aret_annual_m"] = 18
    valid["evidence"]["currency"] = None
    assert any("currency" in r for r in reasons(valid))


def test_short_description_is_rejected(valid):
    valid["description"] = "too short"
    assert any("description" in r for r in reasons(valid))


def test_unknown_customer_domain_is_rejected(valid):
    valid["customer_domain"] = "Retail"
    assert any("customer_domain" in r for r in reasons(valid))


def test_blank_effort_becomes_u(valid):
    valid["effort_estimate"] = ""
    assert validate_input(valid)["effort_estimate"] == "U"


def test_effort_is_normalised(valid):
    valid["effort_estimate"] = "xl"
    assert validate_input(valid)["effort_estimate"] == "XL"


def test_all_null_evidence_is_accepted_and_stays_null(valid):
    valid["evidence"] = {
        "gmv_aret_annual_m": None,
        "pcii_annual_m": None,
        "b2b_outbound_volume_m": None,
        "currency": None,
    }
    clean = validate_input(valid)
    assert clean["evidence"]["gmv_aret_annual_m"] is None


def test_unknown_fields_are_dropped(valid):
    valid["secret_note"] = "should not pass through"
    assert "secret_note" not in validate_input(valid)


def test_non_object_input_is_rejected():
    assert reasons([])


def test_all_problems_are_reported_together(valid):
    del valid["requester"]
    valid["description"] = "short"
    assert len(reasons(valid)) >= 2

@pytest.mark.parametrize("effort", ["XS", "S", "M", "L", "XL", "U"])
def test_every_effort_value_is_accepted(valid, effort):
    valid["effort_estimate"] = effort
    assert validate_input(valid)["effort_estimate"] == effort


@pytest.mark.parametrize("domain", ["B2B", "B2C", "Both"])
def test_every_customer_domain_is_accepted(valid, domain):
    valid["customer_domain"] = domain
    assert validate_input(valid)["customer_domain"] == domain
