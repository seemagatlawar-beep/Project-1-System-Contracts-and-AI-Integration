"""Validate one input request against the input contract (contracts.md section 2).

Runs before any LLM call. Collects every problem, then raises once.
"""
import math
from datetime import datetime

from src.errors import InputValidationError

CUSTOMER_DOMAINS = {"B2B", "B2C", "Both"}
EFFORTS = {"XS", "S", "M", "L", "XL", "U"}

REQUIRED = [
    "request_id", "requester", "submitted_at", "project_name",
    "description", "expected_outcome", "customer_domain", "evidence",
]
OPTIONAL_TEXT = [
    "affected_area", "stakeholder_category", "stakeholder_impact_driver",
    "target_date", "supporting_notes",
]
NUMBER_FIELDS = ["gmv_aret_annual_m", "pcii_annual_m", "b2b_outbound_volume_m"]
TEXT_EVIDENCE = ["business_criticality", "platform_long_term_impact", "assumptions"]

LIMITS = {  # field: (min_length, max_length)
    "request_id": (1, 100),
    "requester": (1, 200),
    "project_name": (1, 120),
    "description": (30, 3000),
    "expected_outcome": (1, 1000),
}


def _is_number(value):
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def _is_blank(value):
    return value is None or (isinstance(value, str) and not value.strip())


def _is_iso_datetime(value):
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
        return True
    except (ValueError, AttributeError):
        return False


def _check_evidence(evidence):
    errors, clean = [], {}
    has_number = False

    for field in NUMBER_FIELDS:
        value = evidence.get(field)
        if value is None:
            clean[field] = None
        elif not _is_number(value):
            errors.append(f"evidence.{field} must be a number or null")
        elif value < 0:
            errors.append(f"evidence.{field} must be 0 or more")
        else:
            clean[field] = value
            has_number = True

    currency = evidence.get("currency")
    if _is_blank(currency):
        clean["currency"] = None
        if has_number:
            errors.append("evidence.currency is required when an amount is given")
    elif not (
        isinstance(currency, str)
        and len(currency.strip()) == 3
        and currency.strip().isalpha()
    ):
        errors.append("evidence.currency must be a 3-letter code such as EUR")
    else:
        clean["currency"] = currency.strip().upper()

    for field in TEXT_EVIDENCE:
        value = evidence.get(field)
        if _is_blank(value):
            clean[field] = None
        elif not isinstance(value, str):
            errors.append(f"evidence.{field} must be text")
        else:
            clean[field] = value.strip()

    return clean, errors


def validate_input(record):
    """Return a cleaned copy of the record, or raise InputValidationError."""
    if not isinstance(record, dict):
        raise InputValidationError("Input rejected", ["input must be a JSON object"])

    errors = []
    missing = [f for f in REQUIRED if _is_blank(record.get(f))]
    errors += [f"missing required field: {f}" for f in missing]

    for field, (low, high) in LIMITS.items():
        if field in missing:
            continue
        value = record[field]
        if not isinstance(value, str):
            errors.append(f"{field} must be text")
        elif not low <= len(value.strip()) <= high:
            errors.append(f"{field} length must be {low} to {high} characters")

    if "submitted_at" not in missing and not _is_iso_datetime(record["submitted_at"]):
        errors.append("submitted_at must be an ISO 8601 date-time")

    if "customer_domain" not in missing:
        domain = record["customer_domain"]
        if not isinstance(domain, str) or domain not in CUSTOMER_DOMAINS:
            errors.append("customer_domain must be one of B2B, B2C, Both")

    for field in OPTIONAL_TEXT:
        value = record.get(field)
        if not _is_blank(value) and not isinstance(value, str):
            errors.append(f"{field} must be text")

    effort = record.get("effort_estimate")
    if _is_blank(effort):
        effort = "U"
    elif not isinstance(effort, str) or effort.strip().upper() not in EFFORTS:
        errors.append("effort_estimate must be one of XS, S, M, L, XL, U")
    else:
        effort = effort.strip().upper()

    evidence_clean = {}
    if "evidence" not in missing:
        evidence = record["evidence"]
        if not isinstance(evidence, dict):
            errors.append("evidence must be an object")
        else:
            evidence_clean, evidence_errors = _check_evidence(evidence)
            errors += evidence_errors

    if errors:
        raise InputValidationError(f"Input rejected: {len(errors)} problem(s)", errors)

    clean = {
        f: record[f].strip() if isinstance(record[f], str) else record[f]
        for f in REQUIRED
        if f != "evidence"
    }
    clean["evidence"] = evidence_clean
    clean["effort_estimate"] = effort
    for field in OPTIONAL_TEXT:
        if not _is_blank(record.get(field)):
            clean[field] = record[field].strip()
    return clean
