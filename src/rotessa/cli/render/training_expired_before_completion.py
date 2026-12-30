"""Courses that ran out before they were completed."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.training_expired_before_completion import (
    TrainingExpiredBeforeCompletionReport,
)


def training_expired_before_completion_text(report: TrainingExpiredBeforeCompletionReport) -> str:
    """By the day the course was completed."""
    body = listing(
        report.rows,
        "Every course runs out on or after the day it was completed.",
        ["Completed", "Expires", "Carer", "Course", "Days short"],
        lambda row: [
            row.completed_on.isoformat(),
            row.expires_on.isoformat(),
            row.carer_reference,
            row.course,
            str(row.days_short),
        ],
    )
    return (
        f"{body}\n  {report.courses} courses across {report.carers} carers had already run out on "
        "the day they were completed"
    )


def training_expired_before_completion_csv(
    report: TrainingExpiredBeforeCompletionReport,
) -> str:
    """The same rows as a file."""
    return csv_text(
        ["training_id", "carer_reference", "course", "completed_on", "expires_on", "days_short"],
        [
            [
                row.training_id,
                row.carer_reference,
                row.course,
                row.completed_on.isoformat(),
                row.expires_on.isoformat(),
                str(row.days_short),
            ]
            for row in report.rows
        ],
    )
