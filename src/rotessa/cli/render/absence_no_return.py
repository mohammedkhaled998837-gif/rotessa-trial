"""Absences with no return recorded, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.absence_no_return import AbsenceNoReturn


def absence_no_return_text(report: AbsenceNoReturn) -> str:
    """Every ended absence with nothing written down, the oldest first."""
    body = listing(
        report.rows,
        "Every absence in the window has a return recorded.",
        ["Carer", "Kind", "Ended", "Days since"],
        lambda row: [
            row.carer_reference,
            row.kind,
            row.ended_on.isoformat(),
            str(row.days_since),
        ],
    )
    return (
        f"{body}\n  {report.absences} absences ended with no return recorded for "
        f"{report.carers} carers as of {report.as_of.isoformat()}, the oldest "
        f"{report.oldest_days} days"
    )


def absence_no_return_csv(report: AbsenceNoReturn) -> str:
    """The same rows as a file."""
    return csv_text(
        ["carer_reference", "kind", "ended_on", "days_since"],
        [
            [
                row.carer_reference,
                row.kind,
                row.ended_on.isoformat(),
                str(row.days_since),
            ]
            for row in report.rows
        ],
    )
