"""Visits completed before they started."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.visit_completed_before_started import VisitCompletedBeforeStartedReport


def visit_completed_before_started_text(report: VisitCompletedBeforeStartedReport) -> str:
    """By day."""
    body = listing(
        report.rows,
        "Every visit is completed after it started.",
        ["Day", "Client", "Started", "Completed", "Minutes backwards"],
        lambda row: [
            row.visit_date.isoformat(),
            row.client_reference,
            row.started_at.strftime("%Y-%m-%d %H:%M"),
            row.completed_at.strftime("%Y-%m-%d %H:%M"),
            str(row.minutes_backwards),
        ],
    )
    return (
        f"{body}\n  {report.visits} visits across {report.clients} clients are completed before "
        "they started"
    )


def visit_completed_before_started_csv(report: VisitCompletedBeforeStartedReport) -> str:
    """The same rows as a file."""
    return csv_text(
        ["visit_id", "client_reference", "visit_date", "started_at", "completed_at"],
        [
            [
                row.visit_id,
                row.client_reference,
                row.visit_date.isoformat(),
                row.started_at.isoformat(),
                row.completed_at.isoformat(),
            ]
            for row in report.rows
        ],
    )
