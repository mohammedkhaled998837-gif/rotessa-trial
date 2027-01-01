"""How much of the team was supervised, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import percent
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.supervision_coverage import SupervisionCoverage


def supervision_coverage_table(report: SupervisionCoverage) -> ReportTable:
    """Each month's conversations against the team on the books."""
    return ReportTable(
        fields=["month", "conversations", "carers_supervised", "carers_on_books", "covered_bp"],
        rows=[
            (
                row.month_start.isoformat()[:7],
                row.conversations,
                row.carers_supervised,
                row.carers_on_books,
                row.covered_bp,
            )
            for row in report.rows
        ],
        headings=["Month", "Conversations", "Carers", "On books", "Covered"],
        empty="No supervision was held in the window.",
        total=(f"{report.conversations} conversations across the window"),
        display_rows=[
            [
                row.month_start.isoformat()[:7],
                str(row.conversations),
                str(row.carers_supervised),
                str(row.carers_on_books),
                percent(row.covered_bp),
            ]
            for row in report.rows
        ],
    )
