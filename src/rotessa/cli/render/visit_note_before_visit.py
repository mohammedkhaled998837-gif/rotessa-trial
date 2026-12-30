"""Visit notes written before the visit started."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.visit_note_before_visit import NoteBeforeVisitReport


def visit_note_before_visit_text(report: NoteBeforeVisitReport) -> str:
    """By the day of the visit."""
    body = listing(
        report.rows,
        "Every visit note is written after the visit started.",
        ["Day", "Client", "Recorded", "Visit started", "Minutes early"],
        lambda row: [
            row.visit_date.isoformat(),
            row.client_reference,
            row.recorded_at.strftime("%Y-%m-%d %H:%M"),
            row.started_at.strftime("%Y-%m-%d %H:%M"),
            str(row.minutes_early),
        ],
    )
    return (
        f"{body}\n  {report.notes} notes on {report.visits} visits were written before the carer "
        "had started the call"
    )


def visit_note_before_visit_csv(report: NoteBeforeVisitReport) -> str:
    """The same rows as a file."""
    return csv_text(
        ["note_id", "visit_id", "client_reference", "visit_date", "recorded_at", "started_at"],
        [
            [
                row.note_id,
                row.visit_id,
                row.client_reference,
                row.visit_date.isoformat(),
                row.recorded_at.isoformat(),
                row.started_at.isoformat(),
            ]
            for row in report.rows
        ],
    )
