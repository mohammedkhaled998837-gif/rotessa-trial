"""The contracted hours against the delivered ones, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import percent, signed_hours
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.carer_hours_gap import CarerHoursGap


def carer_hours_gap_table(report: CarerHoursGap) -> ReportTable:
    """Each month's contracted hours, the hours delivered and the gap."""
    return ReportTable(
        fields=["month", "contracted_minutes", "delivered_minutes", "gap_minutes", "gap_bp"],
        rows=[
            (
                row.month_start.isoformat()[:7],
                row.contracted_minutes,
                row.delivered_minutes,
                row.gap_minutes,
                row.gap_bp,
            )
            for row in report.rows
        ],
        headings=["Month", "Contracted", "Delivered", "Gap", "Short"],
        empty="No months in the window.",
        total=(f"{signed_hours(report.gap_minutes)} hours between the promise and the work"),
        display_rows=[
            [
                row.month_start.isoformat()[:7],
                signed_hours(row.contracted_minutes),
                signed_hours(row.delivered_minutes),
                signed_hours(row.gap_minutes),
                percent(row.gap_bp),
            ]
            for row in report.rows
        ],
    )
