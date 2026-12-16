"""Create failure-case example files from examples/input_valid.json (synthetic data only)."""
import copy
import json
from pathlib import Path

EX = Path("examples")
base = json.loads((EX / "input_valid.json").read_text(encoding="utf-8"))

GOOD_LLM = {
    "standardised_title": "Shorten the checkout flow",
    "problem_summary": "Customers abandon the checkout because it takes too many steps.",
    "benefit_summary": "Fewer abandoned checkouts and higher conversion.",
    "suggested_business_priority": "Commercial Uplift",
    "suggested_impact_driver": "GMV aRet",
    "suggested_impact_level": "Medium",
    "classification_rationale": "Directly affects sales conversion; an annual GMV figure is given.",
    "evidence_used": ["evidence.gmv_aret_annual_m = 18 EUR"],
    "missing_information": [],
    "assumptions": [],
}


def variant(request_id):
    record = copy.deepcopy(base)
    record["request_id"] = request_id
    return record


def save(name, data):
    (EX / name).write_text(json.dumps(data, indent=2), encoding="utf-8")


missing = variant("FAIL-MISSING-FIELD")
missing.pop("description", None)
save("failure_missing_field.json", missing)

bad_type = variant("FAIL-INVALID-TYPE")
bad_type["evidence"]["gmv_aret_annual_m"] = "eighteen"
save("failure_invalid_type.json", bad_type)

save("failure_llm_not_json_input.json", variant("FAIL-LLM-NOT-JSON"))
save("failure_llm_missing_field_input.json", variant("FAIL-LLM-MISSING-FIELD"))
save("failure_openai_input.json", variant("FAIL-OPENAI"))
save("failure_destination_input.json", variant("FAIL-DESTINATION"))

pending = variant("DEM-PENDING")
pending["evidence"] = {
    k: None for k in ["gmv_aret_annual_m", "pcii_annual_m", "b2b_outbound_volume_m", "currency"]
}
save("input_pending.json", pending)

(EX / "llm_fixture_not_json.txt").write_text(
    "Sure! Here is my analysis: this looks like a Commercial Uplift item.", encoding="utf-8"
)
save("llm_fixture_missing_field.json", {k: v for k, v in GOOD_LLM.items() if k != "benefit_summary"})
print("Created failure examples in examples/")
