"""Medicines with no end date, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.medication_no_end import MedicationNoEnd


def medication_no_end_text(report: MedicationNoEnd) -> str:
    """By client."""
    body = listing(
        report.rows,
        "Every medicine has an end date.",
        ["Client", "Name", "Medicine", "Dose", "Started"],
        lambda row: [
            row.client_reference,
            row.client_name,
            row.name,
            row.dose,
            row.starts_on.isoformat(),
        ],
    )
    return (
        f"{body}\n  {report.medicines} active medicines on {report.clients} clients have no "
        f"end date"
    )


def medication_no_end_csv(report: MedicationNoEnd) -> str:
    """The same rows as a file."""
    return csv_text(
        ["client_reference", "client_name", "name", "dose", "starts_on"],
        [
            [
                row.client_reference,
                row.client_name,
                row.name,
                row.dose,
                row.starts_on.isoformat(),
            ]
            for row in report.rows
        ],
    )
