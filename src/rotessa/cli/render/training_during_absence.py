"""Courses recorded on a day the carer was away."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.training_during_absence import TrainingDuringAbsenceReport


def training_during_absence_text(report: TrainingDuringAbsenceReport) -> str:
    """By the day the course was completed."""
    body = listing(
        report.rows,
        "No course is recorded on a day the carer was away.",
        ["Completed", "Carer", "Course", "Away from", "To", "Kind"],
        lambda row: [
            row.completed_on.isoformat(),
            row.carer_reference,
            row.course,
            row.starts_on.isoformat(),
            row.ends_on.isoformat(),
            row.kind,
        ],
    )
    return (
        f"{body}\n  {report.courses} courses across {report.carers} carers are recorded on a day "
        "the carer was away"
    )


def training_during_absence_csv(report: TrainingDuringAbsenceReport) -> str:
    """The same rows as a file."""
    return csv_text(
        [
            "training_id",
            "carer_reference",
            "course",
            "completed_on",
            "starts_on",
            "ends_on",
            "kind",
        ],
        [
            [
                row.training_id,
                row.carer_reference,
                row.course,
                row.completed_on.isoformat(),
                row.starts_on.isoformat(),
                row.ends_on.isoformat(),
                row.kind,
            ]
            for row in report.rows
        ],
    )
