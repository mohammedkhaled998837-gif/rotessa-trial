"""Visits inside a pause, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.visit_during_pause import VisitDuringPauseReport


def visit_during_pause_text(report: VisitDuringPauseReport) -> str:
    """The earliest first."""
    body = listing(
        report.rows,
        "No visit falls inside a pause on the client's care.",
        ["Visit", "Client", "Day", "Pause", "Reason", "Minutes"],
        lambda row: [
            row.visit_id,
            row.client_reference,
            row.visit_date.isoformat(),
            f"{row.pause_start.isoformat()} to {row.pause_end.isoformat()}",
            row.reason,
            str(row.minutes),
        ],
    )
    return (
        f"{body}\n  {report.visits} visits to {report.clients} clients fall inside a pause, "
        f"{report.minutes} minutes of care nobody wanted on the day"
    )


def visit_during_pause_csv(report: VisitDuringPauseReport) -> str:
    """The same rows as a file."""
    return csv_text(
        ["visit_id", "client_reference", "visit_date", "pause_start", "pause_end", "reason"],
        [
            [
                row.visit_id,
                row.client_reference,
                row.visit_date.isoformat(),
                row.pause_start.isoformat(),
                row.pause_end.isoformat(),
                row.reason,
            ]
            for row in report.rows
        ],
    )
