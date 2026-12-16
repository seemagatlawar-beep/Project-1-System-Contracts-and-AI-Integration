"""Day 2 connection checks. No LLM is called here.

  python -m src.check_connections --tally
  python -m src.check_connections --linear
  python -m src.check_connections --linear-create-test [--dry-run]
  python -m src.check_connections --validate-file examples/input_invalid.json
"""
import argparse
import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

from src import linear_client, tally_source
from src.errors import IntegrationError
from src.input_validation import validate_input

load_dotenv()


def report(record):
    request_id = record.get("request_id", "?")
    try:
        validate_input(record)
        print(f"  {request_id}: VALID")
    except IntegrationError as exc:
        print(f"  {request_id}: {exc.status.upper()}")
        for reason in exc.details:
            print(f"      - {reason}")


def check_tally():
    payload = tally_source.fetch_tally_submissions()
    Path("data").mkdir(exist_ok=True)
    Path("data/tally_raw.json").write_text(
        json.dumps(payload, indent=2), encoding="utf-8"
    )
    questions = payload.get("questions", [])
    submissions = payload.get("submissions", [])
    print(f"Tally OK: {len(submissions)} completed submission(s)")
    print("Question titles (the left side of config/tally_mapping.json must match):")
    for q in questions:
        print(f"  - {q.get('title')!r} ({q.get('type')})")
    print("Mapped and validated:")
    mapping = tally_source.load_mapping()
    for submission in submissions:
        report(tally_source.map_submission(submission, questions, mapping))


def check_linear():
    teams = linear_client.check_connection()
    print(f"Linear OK: key works, {len(teams)} team(s) visible")
    wanted = os.getenv("LINEAR_TEAM_ID")
    by_id = {t["id"]: t for t in teams}
    if wanted in by_id:
        team = by_id[wanted]
        print(f"LINEAR_TEAM_ID matches team: {team['name']} ({team['key']})")
    else:
        print("LINEAR_TEAM_ID does NOT match. Teams you can use:")
        for team in teams:
            print(f"  {team['name']} ({team['key']}): {team['id']}")


def create_test_issue(dry_run):
    issue = linear_client.create_issue(
        title="[TEST] Day 2 connection check",
        description="Created by src.check_connections. Safe to delete.",
        dry_run=dry_run,
    )
    mode = "DRY RUN (no network)" if dry_run else "LIVE"
    print(f"{mode}: {issue['identifier']} {issue['url']}")


def main():
    parser = argparse.ArgumentParser(description="Day 2 connection checks (no LLM).")
    parser.add_argument("--tally", action="store_true")
    parser.add_argument("--linear", action="store_true")
    parser.add_argument("--linear-create-test", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--validate-file", metavar="PATH")
    args = parser.parse_args()

    if not (args.tally or args.linear or args.linear_create_test or args.validate_file):
        parser.print_help()
        return 0

    try:
        if args.validate_file:
            print(f"Validating {args.validate_file}")
            report(tally_source.load_json_file(args.validate_file))
        if args.tally:
            check_tally()
        if args.linear:
            check_linear()
        if args.linear_create_test:
            create_test_issue(args.dry_run)
    except IntegrationError as exc:
        print(f"FAILED ({exc.status}): {exc.message}")
        for reason in exc.details:
            print(f"  - {reason}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
