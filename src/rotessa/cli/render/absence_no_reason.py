"""Absences with no reason, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.absence_no_reason import AbsenceNoReason


def absence_no_reason_text(report: AbsenceNoReason) -> str:
    """The oldest first."""
    body = listing(
        report.rows,
        "Every absence says why.",
        ["Carer", "Name", "Kind", "From", "To"],
        lambda row: [
            row.carer_reference,
            row.carer_name,
            row.kind,
            row.starts_on.isoformat(),
            "" if row.ends_on is None else row.ends_on.isoformat(),
        ],
    )
    return f"{body}\n  {report.absences} absences carry no reason"


def absence_no_reason_csv(report: AbsenceNoReason) -> str:
    """The same rows as a file."""
    return csv_text(
        ["carer_reference", "carer_name", "kind", "starts_on", "ends_on"],
        [
            [
                row.carer_reference,
                row.carer_name,
                row.kind,
                row.starts_on.isoformat(),
                "" if row.ends_on is None else row.ends_on.isoformat(),
            ]
            for row in report.rows
        ],
    )
