"""Validate the LLM output and the final output record against the contracts."""
import json

from src.errors import LLMOutputError, OutputValidationError
from src.priority_matrix import DRIVERS, categories, level_names, priority_index

LLM_TEXT_LIMITS = {
    "standardised_title": (1, 120),
    "problem_summary": (1, 1000),
    "benefit_summary": (1, 1000),
    "classification_rationale": (1, 800),
}
LLM_LIST_FIELDS = ["evidence_used", "missing_information", "assumptions"]
LLM_FIELDS = (
    list(LLM_TEXT_LIMITS)
    + ["suggested_business_priority", "suggested_impact_driver", "suggested_impact_level"]
    + LLM_LIST_FIELDS
)

READY = "Ready for portfolio review"
PENDING = "Pending review"
STATUSES = {READY, PENDING}
OUTPUT_FIELDS = [
    "request_id", "title", "status", "business_priority_category", "impact_driver",
    "impact_level", "priority_index", "index_is_preliminary", "problem_summary",
    "benefit_summary", "evidence_used", "missing_information", "assumptions",
    "customer_domain", "effort_estimate", "confirmed_by", "confirmed_at",
    "llm_level_mismatch",
]


def _is_text(value, low, high):
    return isinstance(value, str) and low <= len(value.strip()) <= high


def _one_of(value, allowed):
    return isinstance(value, str) and value in allowed


def _text_list(value):
    return (
        isinstance(value, list)
        and len(value) <= 10
        and all(isinstance(i, str) and 0 < len(i.strip()) <= 300 for i in value)
    )


def parse_llm_output(raw):
    if not isinstance(raw, str):
        raise LLMOutputError("LLM output is not valid JSON", ["the response was empty"])
    try:
        data = json.loads(raw)
    except ValueError:
        raise LLMOutputError(
            "LLM output is not valid JSON", ["the response could not be parsed as JSON"]
        )
    if not isinstance(data, dict):
        raise LLMOutputError("LLM output is not a JSON object", ["top level must be an object"])
    return data


def validate_llm_output(data, framework):
    """Return a cleaned copy of the LLM answer or raise LLMOutputError."""
    errors = [f"missing field: {f}" for f in LLM_FIELDS if f not in data]

    for field, (low, high) in LLM_TEXT_LIMITS.items():
        if field in data and not _is_text(data[field], low, high):
            errors.append(f"{field} must be text of {low} to {high} characters")
    if "suggested_business_priority" in data and not _one_of(
        data["suggested_business_priority"], categories(framework)
    ):
        errors.append("suggested_business_priority is not an allowed category")
    if "suggested_impact_driver" in data and not _one_of(data["suggested_impact_driver"], DRIVERS):
        errors.append("suggested_impact_driver is not an allowed driver")
    level = data.get("suggested_impact_level")
    if "suggested_impact_level" in data and level is not None and not _one_of(
        level, level_names(framework)
    ):
        errors.append("suggested_impact_level must be an allowed level or null")
    for field in LLM_LIST_FIELDS:
        if field in data and not _text_list(data[field]):
            errors.append(f"{field} must be a list of up to 10 short texts")
    if level is not None and isinstance(data.get("evidence_used"), list) and not data["evidence_used"]:
        errors.append("evidence_used must not be empty when an impact level is suggested")

    if errors:
        raise LLMOutputError(f"LLM output rejected: {len(errors)} problem(s)", errors)

    clean = {}
    for field in LLM_FIELDS:
        value = data[field]
        if isinstance(value, str):
            value = value.strip()
        elif isinstance(value, list):
            value = [item.strip() for item in value]
        clean[field] = value
    return clean


def validate_output_record(record, framework):
    """The final record must meet the output contract before it is sent anywhere."""
    if not isinstance(record, dict):
        raise OutputValidationError("Output record rejected", ["record must be an object"])
    errors = [f"missing field: {f}" for f in OUTPUT_FIELDS if f not in record]
    if errors:
        raise OutputValidationError(f"Output record rejected: {len(errors)} problem(s)", errors)

    status, level, index = record["status"], record["impact_level"], record["priority_index"]
    category = record["business_priority_category"]
    category_ok = _one_of(category, categories(framework))

    if status not in STATUSES:
        errors.append("status must be Ready for portfolio review or Pending review")
    if not _is_text(record["request_id"], 1, 100):
        errors.append("request_id must be text")
    if not _is_text(record["title"], 1, 250):
        errors.append("title must be text of 1 to 250 characters")
    if not category_ok:
        errors.append("business_priority_category is not an allowed category")
    if not _one_of(record["impact_driver"], DRIVERS):
        errors.append("impact_driver is not an allowed driver")
    for field in LLM_LIST_FIELDS:
        if not _text_list(record[field]):
            errors.append(f"{field} must be a list of up to 10 short texts")
    if record["index_is_preliminary"] is not True:
        errors.append("index_is_preliminary must be true")
    if not isinstance(record["llm_level_mismatch"], bool):
        errors.append("llm_level_mismatch must be true or false")

    if status == READY:
        if not _one_of(level, level_names(framework)):
            errors.append("a Ready record needs an impact level")
        elif category_ok and (
            isinstance(index, bool)
            or not isinstance(index, int)
            or index != priority_index(category, level, framework)
        ):
            errors.append("priority_index does not match the matrix")
        if not (isinstance(record["evidence_used"], list) and record["evidence_used"]):
            errors.append("a Ready record needs non-empty evidence_used")
        if not _is_text(record["confirmed_by"], 1, 200) or not _is_text(record["confirmed_at"], 1, 50):
            errors.append("a Ready record must be confirmed by a person")
    elif status == PENDING:
        if level is not None or index is not None:
            errors.append("a Pending record must not have an impact level or index")
        if not (isinstance(record["missing_information"], list) and record["missing_information"]):
            errors.append("a Pending record must explain what is missing")

    if errors:
        raise OutputValidationError(f"Output record rejected: {len(errors)} problem(s)", errors)
    return record
