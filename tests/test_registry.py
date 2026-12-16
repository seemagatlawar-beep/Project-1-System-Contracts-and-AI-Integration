import pytest

from src import registry
from src.errors import RegistryError

ROW = {
    "request_id": "DEM-001",
    "project_name": "Checkout speed-up",
    "business_priority_category": "Commercial Uplift",
    "impact_driver": "GMV aRet",
    "impact_level": "Very High",
    "priority_index": 1,
    "customer_domain": "B2C",
    "effort_estimate": "S",
    "status": "Ready for portfolio review",
    "linear_issue_url": "https://linear.app/example/issue/EX-1",
}


def test_creates_file_with_header_and_row(tmp_path):
    path = tmp_path / "reg.csv"
    assert registry.append_record(ROW, path) is True
    rows = registry.read_register(path)
    assert len(rows) == 1
    assert rows[0]["priority_index"] == "1"
    assert list(rows[0].keys()) == registry.COLUMNS


def test_same_request_id_is_written_only_once(tmp_path):
    path = tmp_path / "reg.csv"
    assert registry.append_record(ROW, path) is True
    assert registry.append_record(ROW, path) is False
    assert len(registry.read_register(path)) == 1


def test_final_rank_is_always_blank(tmp_path):
    path = tmp_path / "reg.csv"
    registry.append_record({**ROW, "final_rank": "1"}, path)
    assert registry.read_register(path)[0]["final_rank"] == ""


def test_formulas_are_neutralised(tmp_path):
    path = tmp_path / "reg.csv"
    registry.append_record({**ROW, "project_name": '=HYPERLINK("http://x")'}, path)
    assert registry.read_register(path)[0]["project_name"].startswith("'=")


def test_missing_request_id_raises(tmp_path):
    with pytest.raises(RegistryError):
        registry.append_record({**ROW, "request_id": ""}, tmp_path / "reg.csv")


def test_non_object_row_raises(tmp_path):
    with pytest.raises(RegistryError):
        registry.append_record("not a row", tmp_path / "reg.csv")


def test_unknown_columns_are_dropped(tmp_path):
    path = tmp_path / "reg.csv"
    registry.append_record({**ROW, "secret": "x"}, path)
    assert "secret" not in registry.read_register(path)[0]


def test_pending_row_has_blank_index(tmp_path):
    path = tmp_path / "reg.csv"
    registry.append_record({**ROW, "priority_index": None, "status": "Pending review"}, path)
    assert registry.read_register(path)[0]["priority_index"] == ""


def test_recorded_at_is_filled(tmp_path):
    path = tmp_path / "reg.csv"
    registry.append_record(ROW, path)
    assert registry.read_register(path)[0]["recorded_at"]
