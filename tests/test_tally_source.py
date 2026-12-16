import pytest
import requests

from src import tally_source
from src.errors import SourceError
from src.input_validation import validate_input

MAPPING = {
    "Your name": "requester",
    "Project name": "project_name",
    "Problem": "description",
    "Outcome": "expected_outcome",
    "Domain": "customer_domain",
    "GMV": "evidence.gmv_aret_annual_m",
    "Currency": "evidence.currency",
}
QUESTIONS = [
    {"id": "q1", "title": "Your name", "type": "INPUT_TEXT"},
    {"id": "q2", "title": "Project name", "type": "INPUT_TEXT"},
    {"id": "q3", "title": "Problem", "type": "TEXTAREA"},
    {"id": "q4", "title": "Outcome", "type": "TEXTAREA"},
    {"id": "q5", "title": "Domain", "type": "DROPDOWN_OPTION"},
    {"id": "q6", "title": "GMV", "type": "INPUT_NUMBER"},
    {"id": "q7", "title": "Currency", "type": "INPUT_TEXT"},
]


def resp(question_id, answer, formatted=None):
    return {
        "questionId": question_id,
        "answer": answer,
        "formattedAnswer": formatted if formatted is not None else str(answer),
    }


def make_submission(skip=None):
    responses = [
        resp("q1", "Alex Example"),
        resp("q2", "Faster checkout"),
        resp("q3", "Customers abandon the checkout because it takes too many steps."),
        resp("q4", "Fewer abandoned checkouts"),
        resp("q5", ["option-id-1"], "B2C"),
        resp("q6", 18, "18"),
        resp("q7", "EUR"),
    ]
    if skip:
        responses = [r for r in responses if r["questionId"] != skip]
    return {"id": "sub_001", "submittedAt": "2026-12-15T09:30:00.000Z", "responses": responses}


class FakeResponse:
    def __init__(self, status=200, body=None):
        self.status_code = status
        self._body = body

    def json(self):
        if self._body is None:
            raise ValueError("no json")
        return self._body


def test_mapped_submission_is_valid():
    record = tally_source.map_submission(make_submission(), QUESTIONS, MAPPING)
    assert record["request_id"] == "sub_001"
    assert record["customer_domain"] == "B2C"  # label, not the option ID
    assert validate_input(record)["evidence"]["gmv_aret_annual_m"] == 18


def test_missing_required_answer_is_rejected_after_mapping():
    record = tally_source.map_submission(make_submission(skip="q4"), QUESTIONS, MAPPING)
    with pytest.raises(Exception) as exc:
        validate_input(record)
    assert "expected_outcome" in " ".join(exc.value.details)


def test_non_numeric_amount_is_rejected_after_mapping():
    submission = make_submission()
    submission["responses"][5] = {"questionId": "q6", "answer": None, "formattedAnswer": "abc"}
    record = tally_source.map_submission(submission, QUESTIONS, MAPPING)
    with pytest.raises(Exception) as exc:
        validate_input(record)
    assert "gmv_aret_annual_m" in " ".join(exc.value.details)


def test_missing_env_raises_source_error(monkeypatch):
    monkeypatch.delenv("TALLY_API_KEY", raising=False)
    monkeypatch.delenv("TALLY_FORM_ID", raising=False)
    with pytest.raises(SourceError):
        tally_source.fetch_tally_submissions()


@pytest.fixture
def tally_env(monkeypatch):
    monkeypatch.setenv("TALLY_API_KEY", "test-key")
    monkeypatch.setenv("TALLY_FORM_ID", "form123")


def test_fetch_success(tally_env, monkeypatch):
    payload = {"questions": [], "submissions": []}
    monkeypatch.setattr(requests, "get", lambda *a, **k: FakeResponse(200, payload))
    assert tally_source.fetch_tally_submissions() == payload


def test_fetch_http_error_raises_source_error(tally_env, monkeypatch):
    monkeypatch.setattr(requests, "get", lambda *a, **k: FakeResponse(401, {}))
    with pytest.raises(SourceError):
        tally_source.fetch_tally_submissions()


def test_fetch_timeout_raises_source_error(tally_env, monkeypatch):
    def boom(*a, **k):
        raise requests.Timeout()

    monkeypatch.setattr(requests, "get", boom)
    with pytest.raises(SourceError):
        tally_source.fetch_tally_submissions()
