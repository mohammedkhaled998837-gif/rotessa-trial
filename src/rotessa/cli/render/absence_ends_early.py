"""Absences that end before they start, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.absence_ends_early import AbsenceEndsEarly


def absence_ends_early_text(report: AbsenceEndsEarly) -> str:
    """The earliest first."""
    body = listing(
        report.rows,
        "Every absence ends after it starts.",
        ["Carer", "Kind", "From", "To", "Days backwards"],
        lambda row: [
            row.carer_reference,
            row.kind,
            row.starts_on.isoformat(),
            row.ends_on.isoformat(),
            str(row.days_backwards),
        ],
    )
    return f"{body}\n  {report.absences} of {report.recorded} absences end before they start"


def absence_ends_early_csv(report: AbsenceEndsEarly) -> str:
    """The same rows as a file."""
    return csv_text(
        ["absence_id", "carer_reference", "kind", "starts_on", "ends_on", "days_backwards"],
        [
            [
                row.absence_id,
                row.carer_reference,
                row.kind,
                row.starts_on.isoformat(),
                row.ends_on.isoformat(),
                str(row.days_backwards),
            ]
            for row in report.rows
        ],
    )
