import copy
import json

import pytest

from src import integration
from src.priority_matrix import load_framework

RECORD = {
    "request_id": "REQ-1",
    "requester": "Alex Example",
    "submitted_at": "2026-12-16T09:00:00Z",
    "project_name": "Faster checkout",
    "description": "Customers abandon the checkout because it takes too many steps and fields.",
    "expected_outcome": "Fewer abandoned checkouts",
    "customer_domain": "B2C",
    "supporting_notes": "internal note that must not be sent",
    "evidence": {"gmv_aret_annual_m": 18, "currency": "EUR"},
}

GOOD_LLM = {
    "standardised_title": "Shorten the checkout flow",
    "problem_summary": "Customers abandon the checkout because it takes too many steps.",
    "benefit_summary": "Fewer abandoned checkouts and higher conversion.",
    "suggested_business_priority": "Commercial Uplift",
    "suggested_impact_driver": "GMV aRet",
    "suggested_impact_level": "Medium",
    "classification_rationale": "Directly affects sales conversion; the request gives an annual GMV figure.",
    "evidence_used": ["evidence.gmv_aret_annual_m = 18 EUR"],
    "missing_information": [],
    "assumptions": [],
}


def accept(view):
    """Test stand-in for the person: accept the AI's category and driver."""
    driver = view["suggested_driver"]
    return {
        "category": view["suggested_category"],
        "driver": driver,
        "level": view["derive"](driver),
    }


@pytest.fixture(scope="session")
def framework():
    return load_framework()


@pytest.fixture
def record():
    return copy.deepcopy(RECORD)


@pytest.fixture
def good_llm():
    return copy.deepcopy(GOOD_LLM)


@pytest.fixture
def run(tmp_path, framework):
    """run(record, llm, confirm=None, dry_run=True) -> (result, llm_prompts_received)."""

    def _run(record, llm=None, confirm=None, dry_run=True):
        calls = []
        if callable(llm):
            llm_call = llm
        else:
            def llm_call(system_prompt, user_prompt):
                calls.append(user_prompt)
                return llm if isinstance(llm, str) else json.dumps(llm)

        result = integration.run_pipeline(
            record, framework, llm_call=llm_call, confirm=confirm or accept,
            dry_run=dry_run, processed_path=tmp_path / "processed.json",
            register_path=tmp_path / "register.csv", evidence_dir=tmp_path / "evidence",
        )
        return result, calls

    return _run
