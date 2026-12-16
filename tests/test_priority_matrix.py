import pytest

from src.errors import ConfigError
from src.priority_matrix import (
    categories, impact_level_from_amount, level_names, load_framework, priority_index,
)

FW = load_framework()
CELLS = [(c, l) for c in categories(FW) for l in level_names(FW)]


def test_there_are_30_cells():
    assert len(CELLS) == 30


@pytest.mark.parametrize("category,level", CELLS)
def test_cell_matches_the_formula(category, level):
    expected = FW["business_priority_levels"][category] + FW["impact_levels"][level] - 1
    assert priority_index(category, level, FW) == expected


def test_corners():
    assert priority_index("Commercial Uplift", "Very High", FW) == 1
    assert priority_index("Order Economics", "Very Low", FW) == 8


@pytest.mark.parametrize(
    "driver,amount,expected",
    [
        ("GMV aRet", 60, "Very High"),
        ("GMV aRet", 50, "High"),       # exact boundary falls to the lower level
        ("GMV aRet", 25.01, "High"),
        ("GMV aRet", 25, "Medium"),
        ("GMV aRet", 18, "Medium"),
        ("GMV aRet", 10.01, "Medium"),
        ("GMV aRet", 10, "Low"),
        ("GMV aRet", 1, "Low"),          # the Low / Very Low cut includes its boundary
        ("GMV aRet", 0.99, "Very Low"),
        ("GMV aRet", 0, "Very Low"),
        ("PCII", 10.5, "Very High"),
        ("PCII", 10, "High"),
        ("PCII", 5, "Medium"),
        ("PCII", 0.1, "Low"),
        ("PCII", 0.05, "Very Low"),
        ("B2B Outbound Volume", 7, "High"),
    ],
)
def test_thresholds(driver, amount, expected):
    assert impact_level_from_amount(driver, amount, FW) == expected


def test_no_evidence_is_none_not_very_low():
    assert impact_level_from_amount("GMV aRet", None, FW) is None


def test_unknown_driver_raises():
    with pytest.raises(ConfigError):
        impact_level_from_amount("Business Criticality", 5, FW)


def test_unknown_category_raises():
    with pytest.raises(ConfigError):
        priority_index("Made Up", "High", FW)


def test_broken_config_is_rejected(tmp_path):
    bad = tmp_path / "framework.json"
    bad.write_text('{"impact_levels": {}}', encoding="utf-8")
    with pytest.raises(ConfigError):
        load_framework(bad)


def test_missing_config_is_rejected(tmp_path):
    with pytest.raises(ConfigError):
        load_framework(tmp_path / "nope.json")
