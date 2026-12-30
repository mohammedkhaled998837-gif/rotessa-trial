"""Courses with no provider, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.training_no_provider import TrainingNoProvider


def training_no_provider_text(report: TrainingNoProvider) -> str:
    """By carer."""
    body = listing(
        report.rows,
        "Every course names who taught it.",
        ["Carer", "Name", "Course", "Completed"],
        lambda row: [
            row.carer_reference,
            row.carer_name,
            row.course,
            row.completed_on.isoformat(),
        ],
    )
    return f"{body}\n  {report.courses} courses name no provider"


def training_no_provider_csv(report: TrainingNoProvider) -> str:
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
