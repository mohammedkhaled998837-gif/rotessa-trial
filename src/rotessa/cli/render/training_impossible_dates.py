"""Certificates with impossible dates, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.training_impossible_dates import TrainingImpossibleDates


def training_impossible_dates_text(report: TrainingImpossibleDates) -> str:
    """The earliest first."""
    body = listing(
        report.rows,
        "Every certificate is earned before it expires, and none of them in the future.",
        ["Carer", "Course", "Earned", "Expires", "What is wrong"],
        lambda row: [
            row.carer_reference,
            row.course,
            row.completed_on.isoformat(),
            "" if row.expires_on is None else row.expires_on.isoformat(),
            row.what_is_wrong,
        ],
    )
    return (
        f"{body}\n  {report.records} certificates across {report.carers} carers carry a date that "
        f"cannot be true, read as of {report.as_of.isoformat()}"
    )


def training_impossible_dates_csv(report: TrainingImpossibleDates) -> str:
    """The same rows as a file."""
    return csv_text(
        ["training_id", "carer_reference", "course", "completed_on", "expires_on", "problem"],
        [
            [
                row.training_id,
                row.carer_reference,
                row.course,
                row.completed_on.isoformat(),
                "" if row.expires_on is None else row.expires_on.isoformat(),
                row.what_is_wrong,
            ]
            for row in report.rows
        ],
    )
