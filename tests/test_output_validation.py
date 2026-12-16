import copy

import pytest

from src.errors import LLMOutputError, OutputValidationError
from src.output_validation import (
    LLM_FIELDS, OUTPUT_FIELDS, parse_llm_output, validate_llm_output, validate_output_record,
)

READY = {
    "request_id": "REQ-1", "title": "[REQ-1] Shorten the checkout flow",
    "status": "Ready for portfolio review", "business_priority_category": "Commercial Uplift",
    "impact_driver": "GMV aRet", "impact_level": "Medium", "priority_index": 3,
    "index_is_preliminary": True, "problem_summary": "Too many steps.",
    "benefit_summary": "Fewer abandoned checkouts.", "evidence_used": ["gmv = 18 EUR"],
    "missing_information": [], "assumptions": [], "customer_domain": "B2C",
    "effort_estimate": "M", "confirmed_by": "portfolio manager (terminal)",
    "confirmed_at": "2026-12-16T09:00:00+00:00", "llm_level_mismatch": False,
}
PENDING = {
    **READY, "status": "Pending review", "impact_level": None, "priority_index": None,
    "evidence_used": [], "missing_information": ["No amount given"],
}


def llm_problems(data, framework):
    with pytest.raises(LLMOutputError) as exc:
        validate_llm_output(data, framework)
    return " ".join(exc.value.details)


def out_problems(record, framework):
    with pytest.raises(OutputValidationError) as exc:
        validate_output_record(record, framework)
    return " ".join(exc.value.details)


# ---- LLM output ----

def test_good_answer_passes_and_extra_fields_are_dropped(good_llm, framework):
    good_llm["extra"] = "ignored"
    assert "extra" not in validate_llm_output(good_llm, framework)


def test_not_json_is_rejected():
    with pytest.raises(LLMOutputError):
        parse_llm_output("Sure! Here you go: {oops")


def test_json_array_is_rejected():
    with pytest.raises(LLMOutputError):
        parse_llm_output("[1, 2]")


@pytest.mark.parametrize("field", LLM_FIELDS)
def test_missing_llm_field_is_rejected(good_llm, framework, field):
    del good_llm[field]
    assert field in llm_problems(good_llm, framework)


@pytest.mark.parametrize(
    "field,value",
    [
        ("suggested_business_priority", "Made Up"),
        ("suggested_impact_driver", "Vibes"),
        ("suggested_impact_level", "Huge"),
        ("standardised_title", 42),
        ("evidence_used", [1, 2]),
    ],
)
def test_bad_values_are_rejected(good_llm, framework, field, value):
    good_llm[field] = value
    assert field in llm_problems(good_llm, framework)


def test_null_level_with_no_evidence_is_allowed(good_llm, framework):
    good_llm.update(suggested_impact_level=None, evidence_used=[])
    assert validate_llm_output(good_llm, framework)["suggested_impact_level"] is None


def test_level_without_evidence_is_rejected(good_llm, framework):
    good_llm["evidence_used"] = []
    assert "evidence_used" in llm_problems(good_llm, framework)


# ---- final output record ----

def test_ready_and_pending_records_pass(framework):
    validate_output_record(copy.deepcopy(READY), framework)
    validate_output_record(copy.deepcopy(PENDING), framework)


@pytest.mark.parametrize("field", OUTPUT_FIELDS)
def test_missing_output_field_is_rejected(framework, field):
    record = copy.deepcopy(READY)
    del record[field]
    assert field in out_problems(record, framework)


def test_index_must_match_the_matrix(framework):
    record = copy.deepcopy(READY)
    record["priority_index"] = 1
    assert "matrix" in out_problems(record, framework)


def test_ready_record_needs_a_confirmation(framework):
    record = copy.deepcopy(READY)
    record["confirmed_by"] = ""
    assert "confirmed" in out_problems(record, framework)


def test_ready_record_needs_evidence(framework):
    record = copy.deepcopy(READY)
    record["evidence_used"] = []
    assert "evidence" in out_problems(record, framework)


def test_pending_record_must_not_have_an_index(framework):
    record = copy.deepcopy(PENDING)
    record["priority_index"] = 3
    assert "Pending" in out_problems(record, framework)


def test_unknown_status_is_rejected(framework):
    record = copy.deepcopy(READY)
    record["status"] = "Approved"
    assert "status" in out_problems(record, framework)
