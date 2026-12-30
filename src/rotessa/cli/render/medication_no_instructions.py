"""Medicines with no instructions, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.medication_no_instructions import MedicationNoInstructions


def medication_no_instructions_text(report: MedicationNoInstructions) -> str:
    """By client, then by time of day."""
    body = listing(
        report.rows,
        "Every medicine says how it is given.",
        ["Client", "Name", "Medicine", "Dose", "Due"],
        lambda row: [
            row.client_reference,
            row.client_name,
            row.name,
            row.dose,
            f"{row.due_minute // 60:02d}:{row.due_minute % 60:02d}",
        ],
    )
    return (
        f"{body}\n  {report.medicines} active medicines on {report.clients} clients carry no "
        f"instructions"
    )


def medication_no_instructions_csv(report: MedicationNoInstructions) -> str:
    """The same rows as a file."""
    return csv_text(
        ["client_reference", "client_name", "name", "dose", "due_minute", "starts_on"],
        [
            [
                row.client_reference,
                row.client_name,
                row.name,
                row.dose,
                str(row.due_minute),
                row.starts_on.isoformat(),
            ]
            for row in report.rows
        ],
    )
