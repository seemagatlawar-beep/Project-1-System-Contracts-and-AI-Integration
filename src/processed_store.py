"""Duplicate protection: remembers which request IDs already became Linear issues."""
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from src.errors import RegistryError

STORE_PATH = Path("data/processed_requests.json")


def _load(path):
    path = Path(path)
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise RegistryError(
            "Processed-requests file is unreadable. Fix or restore it before running again."
        ) from exc
    if not isinstance(data, dict):
        raise RegistryError("Processed-requests file has the wrong format.")
    return data


def lookup(request_id, path=STORE_PATH):
    return _load(path).get(request_id)


def save(request_id, issue, path=STORE_PATH):
    path = Path(path)
    data = _load(path)
    data[request_id] = {
        "issue_id": issue.get("id"),
        "issue_identifier": issue.get("identifier"),
        "issue_url": issue.get("url"),
        "processed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    tmp = path.with_suffix(".tmp")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
        os.replace(tmp, path)
    except OSError as exc:
        raise RegistryError(f"Could not save processed request: {exc.strerror}") from exc
