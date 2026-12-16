import pytest

from src import linear_client, processed_store
from src.errors import DestinationError, LLMCallError, RegistryError

ISSUE = {"id": "i1", "identifier": "ENG-1", "url": "https://linear.app/x/issue/ENG-1", "title": "t"}


def evidence_files(tmp_path, pattern):
    return list((tmp_path / "evidence").glob(pattern))


def test_missing_required_field_is_rejected_before_the_llm(run, record, good_llm, tmp_path):
    del record["description"]
    result, calls = run(record, good_llm)
    assert result["status"] == "rejected_input"
    assert calls == []
    assert any("description" in r for r in result["reasons"])
    assert evidence_files(tmp_path, "REQ-1_rejected_input*.json")


def test_invalid_type_is_rejected_before_the_llm(run, record, good_llm):
    record["evidence"]["gmv_aret_annual_m"] = "eighteen"
    result, calls = run(record, good_llm)
    assert result["status"] == "rejected_input"
    assert calls == []


def test_malformed_llm_output_is_rejected_after_one_retry(run, record):
    result, calls = run(record, "Sure! Here is the JSON: {oops")
    assert result["status"] == "rejected_llm"
    assert len(calls) == 2
    assert any("JSON" in r for r in result["reasons"])


def test_llm_output_missing_a_field_is_rejected(run, record, good_llm):
    del good_llm["benefit_summary"]
    result, _ = run(record, good_llm)
    assert result["status"] == "rejected_llm"
    assert any("benefit_summary" in r for r in result["reasons"])


def test_llm_output_with_a_made_up_category_is_rejected(run, record, good_llm):
    good_llm["suggested_business_priority"] = "Made Up"
    result, _ = run(record, good_llm)
    assert result["status"] == "rejected_llm"


def test_openai_failure_is_retry_safe(run, record):
    def broken(system_prompt, user_prompt):
        raise LLMCallError("OpenAI returned HTTP 401")

    result, _ = run(record, broken)
    assert result["status"] == "failed_retry_safe"


def test_destination_failure_is_retry_safe(run, record, good_llm, tmp_path, monkeypatch):
    def fail(*args, **kwargs):
        raise DestinationError("Linear returned HTTP 401")

    monkeypatch.setattr(linear_client, "create_issue", fail)
    result, _ = run(record, good_llm, dry_run=False)
    assert result["status"] == "failed_retry_safe"
    assert not (tmp_path / "processed.json").exists()  # nothing saved, so retry is safe
    assert not (tmp_path / "register.csv").exists()

    monkeypatch.setattr(linear_client, "create_issue", lambda *a, **k: ISSUE)
    again, _ = run(record, good_llm, dry_run=False)
    assert again["status"] == "success"


def test_duplicate_is_not_processed_twice(run, record, good_llm, monkeypatch):
    created = []

    def fake(*args, **kwargs):
        created.append(1)
        return ISSUE

    monkeypatch.setattr(linear_client, "create_issue", fake)
    first, _ = run(record, good_llm, dry_run=False)
    second, calls = run(record, good_llm, dry_run=False)
    assert first["status"] == "success"
    assert second["status"] == "duplicate"
    assert calls == []          # no second LLM call
    assert len(created) == 1    # exactly one Linear issue
    assert second["issue_url"] == ISSUE["url"]


def test_local_save_failure_after_linear_success_needs_a_manual_check(run, record, good_llm, monkeypatch):
    monkeypatch.setattr(linear_client, "create_issue", lambda *a, **k: ISSUE)

    def broken_save(*args, **kwargs):
        raise RegistryError("disk full")

    monkeypatch.setattr(processed_store, "save", broken_save)
    result, _ = run(record, good_llm, dry_run=False)
    assert result["status"] == "needs_manual_check"
    assert any("ENG-1" in r for r in result["reasons"])


def test_ready_record_without_evidence_never_reaches_linear(run, record, good_llm, monkeypatch):
    good_llm.update(
        suggested_impact_driver="Business Criticality",
        suggested_impact_level=None, evidence_used=[],
    )
    monkeypatch.setattr(linear_client, "create_issue",
                        lambda *a, **k: pytest.fail("Linear must not be called"))
    confirm = lambda view: {"category": "Commercial Uplift",
                            "driver": "Business Criticality", "level": "High"}
    result, _ = run(record, good_llm, confirm=confirm, dry_run=False)
    assert result["status"] == "rejected_output"


def test_unreadable_processed_file_stops_the_run(run, record, good_llm, tmp_path):
    (tmp_path / "processed.json").write_text("{not json", encoding="utf-8")
    result, calls = run(record, good_llm, dry_run=False)
    assert result["status"] == "registry_failed"
    assert calls == []


def test_no_secret_ends_up_in_evidence_files(run, record, good_llm, tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-secret-123")
    monkeypatch.setenv("LINEAR_API_KEY", "lin_api_test_secret_456")
    monkeypatch.setattr(linear_client, "create_issue", lambda *a, **k: ISSUE)
    run(record, good_llm, dry_run=False)
    bad = dict(record, request_id="REQ-2")
    del bad["description"]
    run(bad, good_llm)
    text = "".join(p.read_text(encoding="utf-8") for p in (tmp_path / "evidence").glob("*.json"))
    assert text
    assert "sk-test-secret-123" not in text
    assert "lin_api_test_secret_456" not in text
