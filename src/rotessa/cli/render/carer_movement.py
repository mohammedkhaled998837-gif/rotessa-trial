"""Who joined the team, month by month, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.carer_movement import CarerMovement


def carer_movement_table(report: CarerMovement) -> ReportTable:
    """Each month's joiners and the team at its end."""
    return ReportTable(
        fields=["month", "joined", "on_books"],
        rows=[
            (
                row.month_start.isoformat()[:7],
                row.joined,
                row.on_books,
            )
            for row in report.rows
        ],
        headings=["Month", "Joined", "On books"],
        empty="No months in the window.",
        total=(
            f"{report.joined} carers joined in the window; "
            f"{report.active} are active today and {report.inactive} are not"
        ),
    )
