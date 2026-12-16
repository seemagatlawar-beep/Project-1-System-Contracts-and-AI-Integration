"""Impact level and priority index. Pure code, no LLM."""
import json
from pathlib import Path

from src.errors import ConfigError

CONFIG_PATH = Path("config/framework.json")

QUANT_FIELDS = {
    "GMV aRet": "gmv_aret_annual_m",
    "PCII": "pcii_annual_m",
    "B2B Outbound Volume": "b2b_outbound_volume_m",
}
QUALITATIVE_DRIVERS = ["Business Criticality", "Platform / Long-term Impact"]
DRIVERS = list(QUANT_FIELDS) + QUALITATIVE_DRIVERS


def load_framework(path=CONFIG_PATH):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ConfigError(f"Cannot read framework config: {type(exc).__name__}") from exc
    if not isinstance(data, dict):
        raise ConfigError("framework.json must be a JSON object")

    problems = []
    if len(data.get("impact_levels", {})) != 5:
        problems.append("impact_levels must have exactly 5 levels")
    for category in data.get("business_priority_levels", {}):
        row = data.get("matrix", {}).get(category)
        if not (isinstance(row, list) and len(row) == 5):
            problems.append(f"matrix row missing or not 5 values: {category}")
    for driver in QUANT_FIELDS:
        thresholds = data.get("quantitative_thresholds_m", {}).get(driver)
        if not (isinstance(thresholds, list) and len(thresholds) == 4):
            problems.append(f"thresholds missing or not 4 values: {driver}")
    if problems:
        raise ConfigError("framework.json is invalid", problems)
    return data


def categories(framework):
    return list(framework["business_priority_levels"])


def level_names(framework):
    levels = framework["impact_levels"]
    return sorted(levels, key=levels.get)  # Very High ... Very Low


def impact_level_from_amount(driver, amount, framework):
    """Amount in millions -> impact level. None means no evidence (never 0)."""
    if amount is None:
        return None
    thresholds = framework["quantitative_thresholds_m"].get(driver)
    if thresholds is None:
        raise ConfigError(f"No thresholds configured for driver: {driver}")
    very_high, high, medium, low = thresholds
    names = level_names(framework)
    if amount > very_high:
        return names[0]
    if amount > high:
        return names[1]
    if amount > medium:
        return names[2]
    if amount >= low:  # the Low / Very Low cut includes its boundary
        return names[3]
    return names[4]


def priority_index(category, level, framework):
    if category not in framework["matrix"] or level not in framework["impact_levels"]:
        raise ConfigError(f"Unknown category or impact level: {category!r}, {level!r}")
    return framework["matrix"][category][framework["impact_levels"][level] - 1]
