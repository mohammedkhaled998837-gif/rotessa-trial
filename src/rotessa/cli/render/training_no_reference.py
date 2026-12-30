"""Courses with no certificate number, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.training_no_reference import TrainingNoReference


def training_no_reference_text(report: TrainingNoReference) -> str:
    """By carer."""
    body = listing(
        report.rows,
        "Every course carries its certificate number.",
        ["Carer", "Name", "Course", "Completed"],
        lambda row: [
            row.carer_reference,
            row.carer_name,
            row.course,
            row.completed_on.isoformat(),
        ],
    )
    return f"{body}\n  {report.courses} courses carry no certificate number"


def training_no_reference_csv(report: TrainingNoReference) -> str:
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
