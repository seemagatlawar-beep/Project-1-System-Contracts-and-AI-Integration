"""Destination system: Linear (GraphQL). Only this file talks to Linear."""
import os

import requests
from dotenv import load_dotenv

from src.errors import DestinationError

load_dotenv()

LINEAR_URL = "https://api.linear.app/graphql"

TEAMS_QUERY = "query { teams { nodes { id name key } } }"

CREATE_MUTATION = """
mutation IssueCreate($input: IssueCreateInput!) {
  issueCreate(input: $input) {
    success
    issue { id identifier url title }
  }
}
"""


def _messages(body):
    if not isinstance(body, dict):
        return []
    return [
        str(e.get("message", ""))[:200]
        for e in body.get("errors", [])
        if isinstance(e, dict)
    ]


def _post(query, variables=None):
    api_key = os.getenv("LINEAR_API_KEY")
    if not api_key:
        raise DestinationError("LINEAR_API_KEY is not set in .env")

    try:
        response = requests.post(
            LINEAR_URL,
            json={"query": query, "variables": variables or {}},
            headers={"Authorization": api_key, "Content-Type": "application/json"},
            timeout=20,
        )
    except requests.RequestException as exc:
        raise DestinationError(f"Linear request failed: {type(exc).__name__}") from exc

    try:
        body = response.json()
    except ValueError:
        body = None

    if response.status_code != 200:
        raise DestinationError(
            f"Linear returned HTTP {response.status_code}", _messages(body)
        )
    if body is None:
        raise DestinationError("Linear returned invalid JSON")
    if body.get("errors"):
        raise DestinationError("Linear returned GraphQL errors", _messages(body))
    return body.get("data") or {}


def check_connection():
    """Read-only check. Returns the list of teams the key can see."""
    data = _post(TEAMS_QUERY)
    return data.get("teams", {}).get("nodes", [])


def create_issue(title, description, label_ids=None, dry_run=False):
    """Create one Linear issue. dry_run=True returns a mock result, no network."""
    if dry_run:
        return {
            "id": "mock-id",
            "identifier": "MOCK-1",
            "url": "https://linear.app/mock/issue/MOCK-1",
            "title": title,
            "dry_run": True,
        }

    team_id = os.getenv("LINEAR_TEAM_ID")
    if not team_id:
        raise DestinationError("LINEAR_TEAM_ID is not set in .env")

    issue_input = {"teamId": team_id, "title": title, "description": description}
    if label_ids:
        issue_input["labelIds"] = label_ids

    data = _post(CREATE_MUTATION, {"input": issue_input})
    result = data.get("issueCreate") or {}
    if not result.get("success") or not result.get("issue"):
        raise DestinationError("Linear did not confirm the issue was created")
    return result["issue"]
