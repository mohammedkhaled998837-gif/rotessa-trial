"""Weeks of rota never sent to the carers, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.rota_unpublished import RotaUnpublished


def rota_unpublished_table(report: RotaUnpublished) -> ReportTable:
    """The soonest week first."""
    return ReportTable(
        fields=["week_start", "week_end", "visits", "unassigned"],
        rows=[
            (
                row.week_start.isoformat(),
                row.week_end.isoformat(),
                row.visits,
                row.unassigned,
            )
            for row in report.rows
        ],
        headings=["Week", "To", "Visits", "Unassigned"],
        empty="Every week ahead has been published.",
        total=(f"{report.weeks} weeks ahead are unpublished, {report.visits} visits"),
    )
