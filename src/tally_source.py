"""Source system: Tally. Loads submissions (live API or JSON file) and maps
them to the input contract. No LLM here."""
import json
import os
from pathlib import Path

import requests
from dotenv import load_dotenv

from src.errors import SourceError

load_dotenv()

TALLY_API = "https://api.tally.so"
MAPPING_PATH = Path("config/tally_mapping.json")
NUMBER_FIELDS = {
    "evidence.gmv_aret_annual_m",
    "evidence.pcii_annual_m",
    "evidence.b2b_outbound_volume_m",
}


def load_json_file(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        raise SourceError(f"File not found: {path}")
    except json.JSONDecodeError as exc:
        raise SourceError(f"File is not valid JSON: {path} ({exc.msg})")


def load_mapping(path=MAPPING_PATH):
    mapping = load_json_file(path)
    if not isinstance(mapping, dict):
        raise SourceError("tally_mapping.json must be a JSON object")
    return {title.strip(): field for title, field in mapping.items()}


def fetch_tally_submissions(limit=50):
    """GET completed submissions. First page only (enough for this project)."""
    api_key = os.getenv("TALLY_API_KEY")
    form_id = os.getenv("TALLY_FORM_ID")
    if not api_key or not form_id:
        raise SourceError("TALLY_API_KEY and TALLY_FORM_ID must be set in .env")

    try:
        response = requests.get(
            f"{TALLY_API}/forms/{form_id}/submissions",
            headers={"Authorization": f"Bearer {api_key}"},
            params={"filter": "completed", "limit": limit},
            timeout=15,
        )
    except requests.RequestException as exc:
        raise SourceError(f"Tally request failed: {type(exc).__name__}") from exc

    if response.status_code != 200:
        raise SourceError(f"Tally returned HTTP {response.status_code}")
    try:
        return response.json()
    except ValueError:
        raise SourceError("Tally returned invalid JSON")


def _extract(response, is_number):
    answer = response.get("answer")
    formatted = response.get("formattedAnswer")
    if is_number:
        if isinstance(answer, (int, float)) and not isinstance(answer, bool):
            return answer
        if isinstance(formatted, str) and formatted.strip():
            try:
                return float(formatted.replace(",", ""))
            except ValueError:
                return formatted  # not a number: validation will reject it
        return None
    # 1. Text label from Tally, if it gives one
    if isinstance(formatted, str) and formatted.strip():
        return formatted.strip()
    # 2. Plain text answer
    if isinstance(answer, str) and answer.strip():
        return answer.strip()
    # 3. Dropdown answers come as a list of texts
    if isinstance(answer, list):
        parts = [str(a).strip() for a in answer if isinstance(a, str) and a.strip()]
        if parts:
            return ", ".join(parts)
    return None


def map_submission(submission, questions, mapping):
    """Turn one Tally submission into an input-contract record."""
    titles = {q.get("id"): (q.get("title") or "").strip() for q in questions}
    record = {
        "request_id": submission.get("id"),  # Tally submission ID is the request_id
        "submitted_at": submission.get("submittedAt"),
        "evidence": {},
    }
    for response in submission.get("responses", []):
        field = mapping.get(titles.get(response.get("questionId"), ""))
        if not field:
            continue
        value = _extract(response, field in NUMBER_FIELDS)
        if field.startswith("evidence."):
            record["evidence"][field.split(".", 1)[1]] = value
        else:
            record[field] = value
    return record


def load_tally_records():
    payload = fetch_tally_submissions()
    mapping = load_mapping()
    questions = payload.get("questions", [])
    return [
        map_submission(sub, questions, mapping)
        for sub in payload.get("submissions", [])
    ]
