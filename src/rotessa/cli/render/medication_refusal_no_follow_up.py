"""Refusals nobody followed up, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.medication_refusal_no_follow_up import MedicationRefusalNoFollowUp


def medication_refusal_no_follow_up_text(report: MedicationRefusalNoFollowUp) -> str:
    """The earliest first."""
    body = listing(
        report.rows,
        "Every refused dose was given again or written up.",
        ["Client", "Medicine", "Due", "Note"],
        lambda row: [
            row.client_reference,
            row.medicine,
            row.due_on.isoformat(),
            row.note,
        ],
    )
    return (
        f"{body}\n  {report.unfollowed} refused doses for {report.clients} clients were never "
        "recorded as given again"
    )


def medication_refusal_no_follow_up_csv(report: MedicationRefusalNoFollowUp) -> str:
    """The same rows as a file."""
    return csv_text(
        ["event_id", "client_reference", "medicine", "due_on", "note"],
        [
            [
                row.event_id,
                row.client_reference,
                row.medicine,
                row.due_on.isoformat(),
                row.note,
            ]
            for row in report.rows
        ],
    )
