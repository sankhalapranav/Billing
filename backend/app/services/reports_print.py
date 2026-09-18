"""Browser Print-to-PDF view for the Reports page -- same pattern as
print_templates.py/papers.py/register_print.py (the browser's own
Print/Save-as-PDF, never a server-side PDF library), reused generically
here for every report on that page instead of one bespoke template per
report, since they're all just "rows with a date range" shaped.
"""
from __future__ import annotations

REPORT_PRINT_CSS = """
@page { size: A4 landscape; margin: 10mm; }
body { font-family: 'Noto Sans', Arial, sans-serif; font-size: 11px; color: #1a1a1a; }
h1 { text-align: center; font-size: 16px; margin: 2px 0; }
.subtitle { text-align: center; font-size: 11px; color: #444; margin-bottom: 10px; }
table { width: 100%; border-collapse: collapse; margin-top: 8px; }
th, td { border: 1px solid #999; padding: 4px 6px; font-size: 10px; text-align: left; }
th { background: #f0f0f0; }
.nil { color: #999; font-style: italic; text-align: center; }
.no-print { display: none; }
@media screen { body { max-width: 297mm; margin: 12px auto; border: 1px solid #ddd; padding: 10mm; }
  .no-print { display: block; margin-bottom: 12px; } }
.btn { padding: 6px 14px; margin-right: 6px; border: 1px solid #0a7; background: #0a7; color: #fff;
  border-radius: 4px; cursor: pointer; font-size: 13px; }
"""


def _fmt(value) -> str:
    if value is None or value == "":
        return "-"
    if isinstance(value, float):
        return f"{value:,.2f}"
    return str(value)


def render_tabular_report(
    title: str,
    rows: list[dict],
    columns: list[tuple[str, str]],
    date_from: str | None = None,
    date_to: str | None = None,
) -> str:
    """`columns` is a list of (dict key, display label) pairs, in the
    order they should print. `date_from`/`date_to` are only ever shown in
    the subtitle when the caller actually filtered by them -- a report
    with no date field (Stock, Farmers) simply omits the range line."""
    header = "".join(f"<th>{label}</th>" for _, label in columns)
    body_rows = "".join(
        "<tr>" + "".join(f"<td>{_fmt(row.get(key))}</td>" for key, _ in columns) + "</tr>" for row in rows
    ) or f'<tr><td colspan="{len(columns)}" class="nil">No records for this range.</td></tr>'

    range_label = ""
    if date_from or date_to:
        range_label = f"<div class=\"subtitle\">{date_from or 'start'} to {date_to or 'today'}</div>"

    body = f"""<h1>{title}</h1>
{range_label}
<table><thead><tr>{header}</tr></thead><tbody>{body_rows}</tbody></table>
"""
    return f"""<!doctype html><html><head><meta charset="utf-8">
<title>{title}</title>
<style>{REPORT_PRINT_CSS}</style></head><body>
<div class="no-print"><button class="btn" onclick="window.print()">Print</button></div>
{body}
</body></html>"""
