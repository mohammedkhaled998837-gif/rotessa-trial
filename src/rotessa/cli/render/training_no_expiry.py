"""Courses with no expiry date, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.training_no_expiry import TrainingNoExpiry


def training_no_expiry_text(report: TrainingNoExpiry) -> str:
    """By carer."""
    body = listing(
        report.rows,
        "Every course carries an expiry date.",
        ["Carer", "Name", "Course", "Completed"],
        lambda row: [
            row.carer_reference,
            row.carer_name,
            row.course,
            row.completed_on.isoformat(),
        ],
    )
    return f"{body}\n  {report.courses} courses on {report.carers} carers carry no expiry date"


def training_no_expiry_csv(report: TrainingNoExpiry) -> str:
    """The same rows as a file."""
    return csv_text(
        ["carer_reference", "carer_name", "course", "completed_on"],
        [
            [
                row.carer_reference,
                row.carer_name,
                row.course,
                row.completed_on.isoformat(),
            ]
            for row in report.rows
        ],
    )
