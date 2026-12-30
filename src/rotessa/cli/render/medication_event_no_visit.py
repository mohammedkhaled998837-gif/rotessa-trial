"""Doses with no visit, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.medication_event_no_visit import MedicationEventNoVisit


def medication_event_no_visit_text(report: MedicationEventNoVisit) -> str:
    """The earliest first."""
    body = listing(
        report.rows,
        "Every dose is recorded against the visit it was given in.",
        ["Client", "Medicine", "Due", "Outcome", "Recorded by"],
        lambda row: [
            row.client_reference,
            row.medicine,
            row.due_on.isoformat(),
            row.outcome,
            row.recorded_by,
        ],
    )
    return (
        f"{body}\n  {report.doses} doses for {report.clients} clients carry no visit, "
        f"{report.given} of them recorded as given"
    )


def medication_event_no_visit_csv(report: MedicationEventNoVisit) -> str:
    """The same rows as a file."""
    return csv_text(
        ["event_id", "client_reference", "medicine", "due_on", "outcome", "recorded_by"],
        [
            [
                row.event_id,
                row.client_reference,
                row.medicine,
                row.due_on.isoformat(),
                row.outcome,
                row.recorded_by,
            ]
            for row in report.rows
        ],
    )
