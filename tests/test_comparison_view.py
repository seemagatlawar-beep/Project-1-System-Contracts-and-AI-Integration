import pytest

from src import comparison_view, registry

BASE = {
    "project_name": "P",
    "business_priority_category": "Commercial Uplift",
    "customer_domain": "B2C",
    "status": "Ready for portfolio review",
}


def row(request_id, index, impact="High", effort="M", **extra):
    return {
        **BASE,
        "request_id": request_id,
        "priority_index": index if index is not None else "",
        "impact_level": impact,
        "effort_estimate": effort,
        **extra,
    }


def test_sorted_lowest_index_first_and_pending_last():
    rows = [row("B", 3), row("C", None, impact=""), row("A", 1)]
    assert [r["request_id"] for r in comparison_view.sort_rows(rows)] == ["A", "B", "C"]


@pytest.mark.parametrize(
    "impact,effort,expected",
    [
        ("Very High", "S", "Quick win"),
        ("High", "XS", "Quick win"),
        ("Very High", "XL", "Strategic bet"),
        ("High", "L", "Strategic bet"),
        ("Medium", "S", ""),
        ("High", "M", ""),
        ("High", "U", "Needs refinement"),
    ],
)
def test_tags(impact, effort, expected):
    assert comparison_view.tag_for({"impact_level": impact, "effort_estimate": effort}) == expected


def test_html_escapes_untrusted_text():
    html_out = comparison_view.render_html([row("A", 1, project_name="<script>alert(1)</script>")])
    assert "<script>alert(1)</script>" not in html_out
    assert "&lt;script&gt;" in html_out


def test_only_https_links_are_rendered():
    bad = comparison_view.render_html([row("A", 1, linear_issue_url="javascript:alert(1)")])
    good = comparison_view.render_html([row("A", 1, linear_issue_url="https://linear.app/x/issue/X-1")])
    assert "javascript:" not in bad
    assert 'href="https://linear.app/x/issue/X-1"' in good


def test_empty_register_renders():
    assert "<table>" in comparison_view.render_html([])


def test_write_view_from_register(tmp_path):
    reg, out = tmp_path / "reg.csv", tmp_path / "view.html"
    registry.append_record(row("A", 1), reg)
    registry.append_record(row("B", None, impact=""), reg)
    assert comparison_view.write_view(reg, out) == 2
    text = out.read_text(encoding="utf-8")
    assert "Final rank" in text and "pending" in text
