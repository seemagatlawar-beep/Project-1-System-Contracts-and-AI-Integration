import pytest
import requests

from src import linear_client
from src.errors import DestinationError

GOOD = {
    "data": {
        "issueCreate": {
            "success": True,
            "issue": {
                "id": "i1",
                "identifier": "ENG-1",
                "url": "https://linear.app/x/issue/ENG-1",
                "title": "T",
            },
        }
    }
}


class FakeResponse:
    def __init__(self, status=200, body=None):
        self.status_code = status
        self._body = body

    def json(self):
        if self._body is None:
            raise ValueError("no json")
        return self._body


def fake_post(result, calls=None):
    def _post(url, **kwargs):
        if calls is not None:
            calls.append((url, kwargs))
        if isinstance(result, Exception):
            raise result
        return result

    return _post


@pytest.fixture(autouse=True)
def env(monkeypatch):
    monkeypatch.setenv("LINEAR_API_KEY", "test-key")
    monkeypatch.setenv("LINEAR_TEAM_ID", "team-123")


def test_create_issue_success_and_request_shape(monkeypatch):
    calls = []
    monkeypatch.setattr(requests, "post", fake_post(FakeResponse(200, GOOD), calls))
    issue = linear_client.create_issue("T", "body", ["label-1"])
    assert issue["identifier"] == "ENG-1"
    url, kwargs = calls[0]
    assert url == "https://api.linear.app/graphql"
    assert kwargs["headers"]["Authorization"] == "test-key"  # no "Bearer"
    sent = kwargs["json"]["variables"]["input"]
    assert sent["teamId"] == "team-123"
    assert sent["labelIds"] == ["label-1"]


def test_http_error_raises(monkeypatch):
    body = {"errors": [{"message": "Authentication required"}]}
    monkeypatch.setattr(requests, "post", fake_post(FakeResponse(401, body)))
    with pytest.raises(DestinationError) as exc:
        linear_client.create_issue("T", "body")
    assert "401" in exc.value.message


def test_graphql_errors_with_http_200_raise(monkeypatch):
    body = {"errors": [{"message": "bad input"}], "data": None}
    monkeypatch.setattr(requests, "post", fake_post(FakeResponse(200, body)))
    with pytest.raises(DestinationError):
        linear_client.create_issue("T", "body")


def test_success_false_with_http_200_raises(monkeypatch):
    body = {"data": {"issueCreate": {"success": False, "issue": None}}}
    monkeypatch.setattr(requests, "post", fake_post(FakeResponse(200, body)))
    with pytest.raises(DestinationError):
        linear_client.create_issue("T", "body")


def test_network_timeout_raises(monkeypatch):
    monkeypatch.setattr(requests, "post", fake_post(requests.Timeout()))
    with pytest.raises(DestinationError):
        linear_client.create_issue("T", "body")


def test_invalid_json_response_raises(monkeypatch):
    monkeypatch.setattr(requests, "post", fake_post(FakeResponse(200, None)))
    with pytest.raises(DestinationError):
        linear_client.create_issue("T", "body")


def test_missing_api_key_raises(monkeypatch):
    monkeypatch.delenv("LINEAR_API_KEY", raising=False)
    with pytest.raises(DestinationError):
        linear_client.create_issue("T", "body")


def test_missing_team_id_raises(monkeypatch):
    monkeypatch.delenv("LINEAR_TEAM_ID", raising=False)
    with pytest.raises(DestinationError):
        linear_client.create_issue("T", "body")


def test_dry_run_makes_no_network_call(monkeypatch):
    def forbidden(*a, **k):
        raise AssertionError("network must not be used in dry run")

    monkeypatch.setattr(requests, "post", forbidden)
    issue = linear_client.create_issue("T", "body", dry_run=True)
    assert issue["dry_run"] is True
