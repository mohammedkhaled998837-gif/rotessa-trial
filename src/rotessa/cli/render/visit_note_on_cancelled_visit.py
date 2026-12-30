"""Notes recorded on a cancelled visit."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.visit_note_on_cancelled_visit import NoteOnCancelledVisitReport


def visit_note_on_cancelled_visit_text(report: NoteOnCancelledVisitReport) -> str:
    """By the day of the visit."""
    body = listing(
        report.rows,
        "No note is recorded on a visit that was cancelled.",
        ["Day", "Client", "Recorded"],
        lambda row: [
            row.visit_date.isoformat(),
            row.client_reference,
            row.recorded_at.strftime("%Y-%m-%d %H:%M"),
        ],
    )
    return (
        f"{body}\n  {report.notes} notes on {report.visits} cancelled visits say a carer was there "
        "on a day the rota says nobody went"
    )


def visit_note_on_cancelled_visit_csv(report: NoteOnCancelledVisitReport) -> str:
    """The same rows as a file."""
    return csv_text(
        ["note_id", "visit_id", "client_reference", "visit_date", "recorded_at"],
        [
            [
                row.note_id,
                row.visit_id,
                row.client_reference,
                row.visit_date.isoformat(),
                row.recorded_at.isoformat(),
            ]
            for row in report.rows
        ],
    )
