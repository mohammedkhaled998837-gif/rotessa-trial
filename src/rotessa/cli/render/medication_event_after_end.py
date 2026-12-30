"""Medication events dated after the medicine ended."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.medication_event_after_end import EventAfterMedicineEndReport


def medication_event_after_end_text(report: EventAfterMedicineEndReport) -> str:
    """By the day the round fell due."""
    body = listing(
        report.rows,
        "Every round falls due on or before the day the medicine ends.",
        ["Due", "Medicine", "Client", "Ends", "Days late"],
        lambda row: [
            row.due_on.isoformat(),
            row.name,
            row.client_reference,
            row.ends_on.isoformat(),
            str(row.days_late),
        ],
    )
    return (
        f"{body}\n  {report.events} rounds across {report.clients} clients are dated after the "
        "medicine ended"
    )


def medication_event_after_end_csv(report: EventAfterMedicineEndReport) -> str:
    """The same rows as a file."""
    return csv_text(
        ["event_id", "medication_id", "name", "client_reference", "due_on", "ends_on"],
        [
            [
                row.event_id,
                row.medication_id,
                row.name,
                row.client_reference,
                row.due_on.isoformat(),
                row.ends_on.isoformat(),
            ]
            for row in report.rows
        ],
    )
