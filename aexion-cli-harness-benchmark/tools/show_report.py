"""show_report.py - print the newest Markdown report (safe to delete)."""
from config import REPORTS_DIR

reports = sorted(REPORTS_DIR.glob("report_*.md"))
if not reports:
    print("no reports yet")
else:
    print(f"== {reports[-1]} ==")
    print(reports[-1].read_text(encoding="utf-8"))
