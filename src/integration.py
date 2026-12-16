"""End-to-end run: source -> validate -> LLM -> validate -> human confirmation
-> Linear -> register. The LLM is one step; this code controls the workflow."""
import argparse
import json
import logging
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

from src import linear_client, processed_store, registry, tally_source
from src.logging_setup import setup_logging
from src.errors import IntegrationError, SourceError
from src.input_validation import validate_input
from src.llm_transform import PROMPT_VERSION, get_model, transform_request
from src.output_validation import validate_output_record
from src.priority_matrix import (
    DRIVERS, QUANT_FIELDS, categories, impact_level_from_amount, level_names,
    load_framework, priority_index,
)

log = logging.getLogger("intake")

EVIDENCE_DIR = Path("evidence")
CONFIRMED_BY = "portfolio manager (terminal)"
READY = "Ready for portfolio review"
PENDING = "Pending review"
OK_OUTCOMES = {"success", "duplicate"}


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def derive_level(driver, evidence, framework):
    """Quantitative drivers: the level comes from the number, never from the LLM."""
    field = QUANT_FIELDS.get(driver)
    if field is None:
        return None
    return impact_level_from_amount(driver, evidence.get(field), framework)


# ---------- human confirmation (terminal) ----------

def _ask(title, options, suggested, allow_skip=False):
    print(f"\n{title}")
    for number, option in enumerate(options, 1):
        mark = "   <- AI suggestion" if option == suggested else ""
        print(f"  {number}. {option}{mark}")
    hint = "Enter = accept suggestion, or type a number" if suggested in options else "type a number"
    if allow_skip:
        hint += ", s = skip (needs more evidence)"
    while True:
        try:
            answer = input(f"Your choice ({hint}): ").strip().lower()
        except EOFError:
            raise IntegrationError("No terminal input available for the confirmation step")
        if answer == "" and suggested in options:
            return suggested
        if allow_skip and answer == "s":
            return None
        if answer.isdigit() and 1 <= int(answer) <= len(options):
            return options[int(answer) - 1]
        print("Please enter one of the numbers shown.")


def terminal_confirm(view):
    print("\n--- AI suggestion (you decide) ---")
    print(f"Title:     {view['title']}")
    print(f"Rationale: {view['rationale']}")
    category = _ask("Business priority category", view["categories"], view["suggested_category"])
    driver = _ask("Impact driver", view["drivers"], view["suggested_driver"])
    if driver in QUANT_FIELDS:
        level = view["derive"](driver)
        if level is None:
            print("\nNo amount was given for this driver, so the request becomes 'Pending review'.")
        else:
            print(f"\nImpact level calculated from the amount: {level}")
    else:
        level = _ask(
            "Impact level (qualitative driver: you decide)",
            view["levels"], view["suggested_level"], allow_skip=True,
        )
    return {"category": category, "driver": driver, "level": level}


# ---------- building the output ----------

def build_output_record(clean, llm, decision, framework):
    level = decision["level"]
    driver = decision["driver"]
    field = QUANT_FIELDS.get(driver)

    evidence = list(llm["evidence_used"])
    amount = clean["evidence"].get(field) if field else None
    if field and amount is not None:
        currency = clean["evidence"].get("currency") or ""
        evidence.append(
            f"evidence.{field} = {amount} {currency} (millions) -> calculated impact level {level}"
        )

    missing = list(llm["missing_information"])
    if level is None:
        missing.append(
            f"No amount given for {driver} (evidence.{field})" if field
            else "Impact level not confirmed by the portfolio manager"
        )

    return {
        "request_id": clean["request_id"],
        "title": f"[{clean['request_id']}] {llm['standardised_title']}",
        "status": READY if level else PENDING,
        "business_priority_category": decision["category"],
        "impact_driver": driver,
        "impact_level": level,
        "priority_index": priority_index(decision["category"], level, framework) if level else None,
        "index_is_preliminary": True,
        "problem_summary": llm["problem_summary"],
        "benefit_summary": llm["benefit_summary"],
        "evidence_used": evidence,
        "missing_information": missing,
        "assumptions": llm["assumptions"],
        "customer_domain": clean["customer_domain"],
        "effort_estimate": clean["effort_estimate"],
        "confirmed_by": CONFIRMED_BY,
        "confirmed_at": now_iso(),
        "llm_level_mismatch": llm["suggested_impact_level"] != level,
    }


def _bullets(items):
    return "\n".join(f"- {item}" for item in items) if items else "- none"


def build_issue_description(out):
    index = out["priority_index"] if out["priority_index"] is not None else "not calculated"
    return "\n".join([
        f"**Source request ID:** {out['request_id']}",
        f"**Status:** {out['status']}",
        f"**Preliminary priority index:** {index} (preliminary, not a final priority)",
        f"**Category / driver / impact:** {out['business_priority_category']} / "
        f"{out['impact_driver']} / {out['impact_level'] or 'n/a'}",
        "",
        "## Problem", out["problem_summary"], "",
        "## Expected benefit", out["benefit_summary"], "",
        "## Evidence used", _bullets(out["evidence_used"]), "",
        "## Missing information", _bullets(out["missing_information"]), "",
        "## Assumptions", _bullets(out["assumptions"]), "",
        f"**Effort:** {out['effort_estimate']} | **Customer domain:** {out['customer_domain']}",
        f"**Confirmed by:** {out['confirmed_by']} at {out['confirmed_at']}",
        "",
        "_AI-assisted suggestions, confirmed by a person. Final prioritisation is a human decision._",
    ])


def register_row(clean, out, issue):
    return {
        "request_id": out["request_id"],
        "project_name": clean["project_name"],
        "business_priority_category": out["business_priority_category"],
        "impact_driver": out["impact_driver"],
        "impact_level": out["impact_level"] or "",
        "priority_index": out["priority_index"],
        "customer_domain": out["customer_domain"],
        "effort_estimate": out["effort_estimate"],
        "status": out["status"],
        "linear_issue_url": issue["url"],
    }


# ---------- evidence ----------

def write_evidence(result, details, evidence_dir=EVIDENCE_DIR):
    """One JSON file per run. Never contains keys."""
    try:
        evidence_dir = Path(evidence_dir)
        evidence_dir.mkdir(parents=True, exist_ok=True)
        safe_id = re.sub(r"[^A-Za-z0-9_.-]", "_", str(result.get("request_id") or "unknown"))[:60]
        suffix = "_dryrun" if result["dry_run"] else ""
        path = evidence_dir / f"{safe_id}_{result['status']}{suffix}.json"
        payload = {**result, "model": get_model(), "prompt_version": PROMPT_VERSION, **details}
        path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        return path
    except OSError as exc:
        log.warning("could not write evidence file: %s", exc.strerror)
        return None


# ---------- the pipeline ----------

def _create_issue_for(clean, framework, llm_call, confirm, dry_run,
                      processed_path, register_path, result, details):
    request_id = clean["request_id"]

    llm = transform_request(clean, framework, llm_call)
    details["llm_result"] = llm
    log.info("request %s: AI output valid (prompt %s)", request_id, PROMPT_VERSION)

    view = {
        "title": llm["standardised_title"],
        "rationale": llm["classification_rationale"],
        "categories": categories(framework),
        "drivers": DRIVERS,
        "levels": level_names(framework),
        "suggested_category": llm["suggested_business_priority"],
        "suggested_driver": llm["suggested_impact_driver"],
        "suggested_level": llm["suggested_impact_level"],
        "derive": lambda driver: derive_level(driver, clean["evidence"], framework),
    }
    decision = confirm(view)
    details["decision"] = decision

    out = build_output_record(clean, llm, decision, framework)
    details["output_record"] = out
    validate_output_record(out, framework)
    log.info("request %s: output record valid (%s)", request_id, out["status"])

    issue = linear_client.create_issue(
        out["title"], build_issue_description(out), dry_run=dry_run
    )
    result.update(
        status="success", record_status=out["status"],
        priority_index=out["priority_index"], issue_url=issue["url"],
    )
    log.info("request %s: Linear issue %s", request_id, issue["identifier"])
    if dry_run:
        return

    try:
        processed_store.save(request_id, issue, processed_path)
        registry.append_record(register_row(clean, out, issue), register_path)
    except IntegrationError as exc:
        result.update(
            status="needs_manual_check",
            reasons=[
                f"Issue {issue['identifier']} was created in Linear ({issue['url']}) but saving "
                f"locally failed: {exc.message}. Do not run this request again before "
                "checking Linear."
            ],
        )


def run_pipeline(record, framework, llm_call=None, confirm=None, dry_run=False,
                 processed_path=processed_store.STORE_PATH,
                 register_path=registry.REGISTER_PATH, evidence_dir=EVIDENCE_DIR):
    """Run one request through every step. Always returns a result dict."""
    confirm = confirm or terminal_confirm
    request_id = record.get("request_id") if isinstance(record, dict) else None
    result = {
        "request_id": request_id, "status": None, "record_status": None,
        "priority_index": None, "issue_url": None, "reasons": [],
        "dry_run": dry_run, "finished_at": None,
    }
    details = {}
    try:
        clean = validate_input(record)
        request_id = result["request_id"] = clean["request_id"]
        log.info("request %s: input valid", request_id)

        existing = processed_store.lookup(request_id, processed_path)
        if existing:
            result.update(
                status="duplicate", issue_url=existing.get("issue_url"),
                reasons=[f"already processed as {existing.get('issue_identifier')}"],
            )
        else:
            _create_issue_for(clean, framework, llm_call, confirm, dry_run,
                              processed_path, register_path, result, details)
    except IntegrationError as exc:
        result.update(status=exc.status, reasons=[exc.message] + list(exc.details))
        log.warning("request %s: %s", request_id, exc.status)

    result["finished_at"] = now_iso()
    write_evidence(result, details, evidence_dir)
    log.info("request %s: finished with status %s", request_id, result["status"])
    return result


# ---------- command line ----------

HINTS = {
    "rejected_input": "The request breaks the input contract. Fix the data and submit it again. Nothing was sent to the AI or to Linear.",
    "duplicate": "This request was already processed, so no new issue was created.",
    "rejected_llm": "The AI answer broke the output contract even after one retry. Nothing was created in Linear.",
    "rejected_output": "The final record failed validation, so nothing was created in Linear.",
    "failed_retry_safe": "A system was unreachable or refused the call. Nothing was saved, so it is safe to run the same request again.",
    "needs_manual_check": "The Linear issue exists but local saving failed. Check Linear for this request ID before running again.",
    "registry_failed": "A local file could not be read or written. Fix it before running again.",
    "config_error": "The framework configuration is invalid. Fix config/framework.json.",
    "source_failed": "The input could not be loaded. Check the file or the Tally connection.",
    "failed": "The run stopped before it could finish. See the reasons above.",
}


def print_result(result):
    rid = result["request_id"] or "(no request id)"
    if result["status"] == "success":
        tag = "DRY RUN" if result["dry_run"] else "OK"
        index = result["priority_index"] if result["priority_index"] is not None else "pending"
        print(f"{tag}  {rid}  {result['record_status']}  index {index}  {result['issue_url']}")
        return
    print(f"{result['status'].upper()}  {rid}")
    for reason in result["reasons"]:
        print(f"    - {reason}")
    hint = HINTS.get(result["status"])
    if hint:
        print(f"    What this means: {hint}")



def fixture_llm(path):
    """Use a stored LLM answer instead of calling OpenAI (offline tests, failure evidence)."""
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError:
        raise SourceError(f"Cannot read LLM fixture: {path}")
    return lambda system_prompt, user_prompt: text


def load_inputs(args):
    if args.file:
        data = tally_source.load_json_file(args.file)
        return data if isinstance(data, list) else [data]
    return tally_source.load_tally_records()


def main(argv=None):
    parser = argparse.ArgumentParser(description="Run the portfolio intake integration.")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--file", metavar="PATH", help="JSON file with one request or a list")
    source.add_argument("--tally", action="store_true", help="read completed Tally submissions")
    parser.add_argument("--dry-run", action="store_true",
                        help="mock Linear: nothing is created and nothing is saved")
    parser.add_argument("--llm-fixture", metavar="PATH",
                        help="use a stored LLM answer instead of calling OpenAI")
    args = parser.parse_args(argv)

    setup_logging()
    try:
        framework = load_framework()
        records = load_inputs(args)
        llm_call = fixture_llm(args.llm_fixture) if args.llm_fixture else None
    except IntegrationError as exc:
        print(f"FAILED ({exc.status}): {exc.message}")
        for reason in exc.details:
            print(f"    - {reason}")
        return 1

    results = [run_pipeline(r, framework, llm_call=llm_call, dry_run=args.dry_run) for r in records]
    print()
    for result in results:
        print_result(result)
    return 0 if all(r["status"] in OK_OUTCOMES for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
