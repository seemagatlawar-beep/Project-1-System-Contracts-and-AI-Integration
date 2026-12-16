"""One-page comparison view of the portfolio register (static HTML, no JavaScript).

Shows preliminary indexes only. Final rank is a human decision.
"""
import argparse
import html
from pathlib import Path

from src.registry import REGISTER_PATH, read_register

VIEW_PATH = Path("output/portfolio_view.html")
HIGH_IMPACT = {"Very High", "High"}
EFFORT_ORDER = {"XS": 0, "S": 1, "M": 2, "L": 3, "XL": 4, "U": 5}

HEADERS = [
    "Index", "Request", "Project", "Category", "Impact", "Effort",
    "Domain", "Status", "Tag", "Linear", "Final rank",
]


def tag_for(row):
    """Proposed rule (confirm with the framework owner). Never changes the index."""
    impact = row.get("impact_level", "")
    effort = row.get("effort_estimate", "")
    if effort == "U":
        return "Needs refinement"
    if impact in HIGH_IMPACT and effort in {"XS", "S"}:
        return "Quick win"
    if impact in HIGH_IMPACT and effort in {"L", "XL"}:
        return "Strategic bet"
    return ""


def _index(row):
    try:
        return int(row.get("priority_index", ""))
    except (ValueError, TypeError):
        return None


def sort_rows(rows):
    """Lowest index first; rows without an index (pending review) last."""
    return sorted(
        rows,
        key=lambda r: (
            _index(r) is None,
            _index(r) or 0,
            EFFORT_ORDER.get(r.get("effort_estimate", ""), 9),
            r.get("request_id", ""),
        ),
    )


def _link(url):
    if url.startswith("https://"):
        return f'<a href="{html.escape(url, quote=True)}">open</a>'
    return ""


def render_html(rows):
    body = []
    for r in sort_rows(rows):
        index = str(r.get("priority_index") or "pending")
        cells = [
            html.escape(index),
            html.escape(r.get("request_id", "")),
            html.escape(r.get("project_name", "")),
            html.escape(r.get("business_priority_category", "")),
            html.escape(r.get("impact_level", "") or "-"),
            html.escape(r.get("effort_estimate", "")),
            html.escape(r.get("customer_domain", "")),
            html.escape(r.get("status", "")),
            html.escape(tag_for(r)),
            _link(r.get("linear_issue_url", "")),
            html.escape(r.get("final_rank", "")),
        ]
        body.append("<tr>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr>")

    head = "".join(f"<th>{h}</th>" for h in HEADERS)
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<title>Portfolio comparison (preliminary)</title>
<style>
body {{ font-family: system-ui, sans-serif; margin: 2rem; color: #222; }}
table {{ border-collapse: collapse; width: 100%; }}
th, td {{ border: 1px solid #ccc; padding: 6px 10px; text-align: left; font-size: 14px; }}
th {{ background: #f3f3f3; }}
.note {{ color: #555; max-width: 60rem; }}
</style></head><body>
<h1>Portfolio comparison (preliminary)</h1>
<p class="note">Indexes are preliminary suggestions for portfolio review, not final
priorities. Lowest index = most important. Pending requests are listed last.
Final rank is a human decision and is left blank by this app.</p>
<table><thead><tr>{head}</tr></thead><tbody>
{"".join(body)}
</tbody></table></body></html>
"""


def write_view(register_path=REGISTER_PATH, out_path=VIEW_PATH):
    rows = read_register(register_path)
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(render_html(rows), encoding="utf-8")
    return len(rows)


def main():
    parser = argparse.ArgumentParser(description="Build the comparison view.")
    parser.add_argument("--register", default=str(REGISTER_PATH))
    parser.add_argument("--out", default=str(VIEW_PATH))
    args = parser.parse_args()
    count = write_view(args.register, args.out)
    print(f"View written to {args.out} ({count} row(s))")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
