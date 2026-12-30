"""Medicines that stop before they start, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.medication_ends_early import MedicationEndsEarly


def medication_ends_early_text(report: MedicationEndsEarly) -> str:
    """By client."""
    body = listing(
        report.rows,
        "Every medicine runs from its start to its end.",
        ["Client", "Medicine", "From", "To", "Days backwards", "Status"],
        lambda row: [
            row.client_reference,
            row.name,
            row.starts_on.isoformat(),
            row.ends_on.isoformat(),
            str(row.days_backwards),
            row.status,
        ],
    )
    return (
        f"{body}\n  {report.medicines} medicines for {report.clients} clients stop before they "
        "start"
    )


def medication_ends_early_csv(report: MedicationEndsEarly) -> str:
    """The same rows as a file."""
    return csv_text(
        ["medication_id", "client_reference", "name", "starts_on", "ends_on", "days_backwards"],
        [
            [
                row.medication_id,
                row.client_reference,
                row.name,
                row.starts_on.isoformat(),
                row.ends_on.isoformat(),
                str(row.days_backwards),
            ]
            for row in report.rows
        ],
    )
