"""Portfolio register: one CSV row per processed request (human-facing,
importable into Google Sheets).

Rules: one row per request_id; final_rank is always blank (a human decides).
"""
import argparse
import csv
import json
from datetime import datetime, timezone
from pathlib import Path

from src.errors import RegistryError

REGISTER_PATH = Path("output/portfolio_register.csv")

COLUMNS = [
    "request_id", "project_name", "business_priority_category", "impact_driver",
    "impact_level", "priority_index", "customer_domain", "effort_estimate",
    "status", "linear_issue_url", "final_rank", "recorded_at",
]


def _safe_cell(value):
    """Stop spreadsheet formulas: text starting with = + - @ gets a leading quote."""
    if value is None:
        return ""
    text = str(value)
    if text and text[0] in "=+-@\t\r":
        return "'" + text
    return text


def read_register(path=REGISTER_PATH):
    path = Path(path)
    if not path.exists():
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def append_record(row, path=REGISTER_PATH):
    """Append one row. Returns True if written, False if request_id already exists."""
    if not isinstance(row, dict):
        raise RegistryError("Register row must be an object")
    request_id = _safe_cell(str(row.get("request_id") or "").strip())
    if not request_id:
        raise RegistryError("Cannot write a register row without request_id")

    path = Path(path)
    if any(r["request_id"] == request_id for r in read_register(path)):
        return False

    clean = {col: _safe_cell(row.get(col)) for col in COLUMNS}
    clean["request_id"] = request_id
    clean["final_rank"] = ""  # never filled by the app
    if not clean["recorded_at"]:
        clean["recorded_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")

    path.parent.mkdir(parents=True, exist_ok=True)
    is_new = not path.exists() or path.stat().st_size == 0
    try:
        with open(path, "a", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=COLUMNS)
            if is_new:
                writer.writeheader()
            writer.writerow(clean)
    except OSError as exc:
        raise RegistryError(f"Could not write register: {exc.strerror}") from exc
    return True


def main():
    parser = argparse.ArgumentParser(description="Portfolio register tools.")
    parser.add_argument("--load-json", metavar="PATH", help="append rows from a JSON list")
    parser.add_argument("--register", default=str(REGISTER_PATH))
    args = parser.parse_args()
    if not args.load_json:
        parser.print_help()
        return 0
    try:
        rows = json.loads(Path(args.load_json).read_text(encoding="utf-8"))
        if not isinstance(rows, list):
            raise RegistryError("JSON file must contain a list of rows")
        written = sum(append_record(row, args.register) for row in rows)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"FAILED: {type(exc).__name__}")
        return 1
    except RegistryError as exc:
        print(f"FAILED ({exc.status}): {exc.message}")
        return 1
    print(
        f"Register {args.register}: {written} row(s) written, "
        f"{len(rows) - written} skipped as duplicates"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
