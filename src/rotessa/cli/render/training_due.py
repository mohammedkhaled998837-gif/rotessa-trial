"""Carer courses due soon, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.training_due import TrainingDue


def training_due_text(report: TrainingDue) -> str:
    """Every course due inside the horizon, the soonest first."""
    body = listing(
        report.rows,
        f"No course runs out in the next {report.horizon_days} days.",
        ["Carer", "Course", "Runs out", "Days left"],
        lambda row: [
            row.carer_reference,
            row.course,
            row.expires_on.isoformat(),
            str(row.days_left),
        ],
    )
    return (
        f"{body}\n  {report.courses} courses run out for {report.carers} carers inside "
        f"{report.horizon_days} days of {report.as_of.isoformat()}"
    )


def training_due_csv(report: TrainingDue) -> str:
    """The same rows as a file."""
    return csv_text(
        ["carer_reference", "course", "expires_on", "days_left"],
        [
            [
                row.carer_reference,
                row.course,
                row.expires_on.isoformat(),
                str(row.days_left),
            ]
            for row in report.rows
        ],
    )
