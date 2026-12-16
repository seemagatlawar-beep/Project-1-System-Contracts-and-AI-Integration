import json


def evidence(tmp_path, name):
    return json.loads((tmp_path / "evidence" / name).read_text(encoding="utf-8"))


def test_happy_path_dry_run(run, record, good_llm, tmp_path):
    result, _ = run(record, good_llm)
    assert result["status"] == "success"
    assert result["record_status"] == "Ready for portfolio review"
    assert result["priority_index"] == 3  # Commercial Uplift (1) + Medium (3) - 1
    assert (tmp_path / "evidence" / "REQ-1_success_dryrun.json").exists()
    assert not (tmp_path / "processed.json").exists()  # dry run saves nothing
    assert not (tmp_path / "register.csv").exists()


def test_llm_receives_only_required_fields(run, record, good_llm):
    _, calls = run(record, good_llm)
    for private in ("Alex Example", "REQ-1", "internal note"):
        assert private not in calls[0]
    assert "gmv_aret_annual_m" in calls[0]


def test_python_level_beats_the_llm_level(run, record, good_llm, tmp_path):
    good_llm["suggested_impact_level"] = "Very High"
    run(record, good_llm)
    out = evidence(tmp_path, "REQ-1_success_dryrun.json")["output_record"]
    assert out["impact_level"] == "Medium"
    assert out["priority_index"] == 3
    assert out["llm_level_mismatch"] is True


def test_missing_evidence_means_pending_review(run, record, good_llm):
    record["evidence"] = {"gmv_aret_annual_m": None, "currency": None}
    good_llm.update(
        suggested_impact_level=None, evidence_used=[],
        missing_information=["No financial estimate"],
    )
    result, _ = run(record, good_llm)
    assert result["record_status"] == "Pending review"
    assert result["priority_index"] is None


def test_qualitative_driver_uses_the_persons_level(run, record, good_llm):
    good_llm["suggested_impact_driver"] = "Business Criticality"
    confirm = lambda view: {"category": "Commercial Uplift",
                            "driver": "Business Criticality", "level": "High"}
    result, _ = run(record, good_llm, confirm=confirm)
    assert result["priority_index"] == 2  # 1 + 2 - 1


def test_skipping_a_qualitative_level_means_pending(run, record, good_llm):
    good_llm["suggested_impact_driver"] = "Business Criticality"
    confirm = lambda view: {"category": "Commercial Uplift",
                            "driver": "Business Criticality", "level": None}
    result, _ = run(record, good_llm, confirm=confirm)
    assert result["record_status"] == "Pending review"
    assert result["priority_index"] is None
