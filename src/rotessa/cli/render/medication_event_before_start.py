"""Medication events dated before the medicine started."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.medication_event_before_start import EventBeforeMedicineStartReport


def medication_event_before_start_text(report: EventBeforeMedicineStartReport) -> str:
    """By the day the round fell due."""
    body = listing(
        report.rows,
        "Every round falls due on or after the day the medicine starts.",
        ["Due", "Medicine", "Client", "Starts", "Days early"],
        lambda row: [
            row.due_on.isoformat(),
            row.name,
            row.client_reference,
            row.starts_on.isoformat(),
            str(row.days_early),
        ],
    )
    return (
        f"{body}\n  {report.events} rounds across {report.clients} clients are dated before the "
        "medicine started"
    )


def medication_event_before_start_csv(report: EventBeforeMedicineStartReport) -> str:
    """The same rows as a file."""
    return csv_text(
        ["event_id", "medication_id", "name", "client_reference", "due_on", "starts_on"],
        [
            [
                row.event_id,
                row.medication_id,
                row.name,
                row.client_reference,
                row.due_on.isoformat(),
                row.starts_on.isoformat(),
            ]
            for row in report.rows
        ],
    )
