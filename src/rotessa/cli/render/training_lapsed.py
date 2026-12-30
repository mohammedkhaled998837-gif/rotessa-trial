"""Lapsed carer courses, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.training_lapsed import TrainingLapsed


def training_lapsed_text(report: TrainingLapsed) -> str:
    """Every lapsed course, the longest lapsed first."""
    body = listing(
        report.rows,
        "No carer course has run out as of that day.",
        ["Carer", "Course", "Ran out", "Lapsed"],
        lambda row: [
            row.carer_reference,
            row.course,
            row.expired_on.isoformat(),
            f"{row.lapsed_days}d",
        ],
    )
    return (
        f"{body}\n  {report.courses} courses have run out for {report.carers} carers as of "
        f"{report.as_of.isoformat()}, the longest by {report.longest_days} days"
    )


def training_lapsed_csv(report: TrainingLapsed) -> str:
    """The same rows as a file."""
    return csv_text(
        ["carer_reference", "course", "expired_on", "lapsed_days"],
        [
            [
                row.carer_reference,
                row.course,
                row.expired_on.isoformat(),
                str(row.lapsed_days),
            ]
            for row in report.rows
        ],
    )
