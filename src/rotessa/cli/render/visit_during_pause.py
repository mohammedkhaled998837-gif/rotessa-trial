"""Visits inside a pause, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.visit_during_pause import VisitDuringPauseReport


def visit_during_pause_table(report: VisitDuringPauseReport) -> ReportTable:
    """The earliest first."""
    return ReportTable(
        fields=["visit_id", "client_reference", "visit_date", "pause_start", "pause_end", "reason"],
        rows=[
            (
                row.visit_id,
                row.client_reference,
                row.visit_date.isoformat(),
                row.pause_start.isoformat(),
                row.pause_end.isoformat(),
                row.reason,
            )
            for row in report.rows
        ],
        headings=["Visit", "Client", "Day", "Pause", "Reason", "Minutes"],
        empty="No visit falls inside a pause on the client's care.",
        total=(
            f"{report.visits} visits to {report.clients} clients fall inside a pause, "
            f"{report.minutes} minutes of care nobody wanted on the day"
        ),
        display_rows=[
            [
                row.visit_id,
                row.client_reference,
                row.visit_date.isoformat(),
                f"{row.pause_start.isoformat()} to {row.pause_end.isoformat()}",
                row.reason,
                str(row.minutes),
            ]
            for row in report.rows
        ],
    )
