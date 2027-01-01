"""Courses that ran out before they were completed."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.training_expired_before_completion import (
    TrainingExpiredBeforeCompletionReport,
)


def training_expired_before_completion_table(
    report: TrainingExpiredBeforeCompletionReport,
) -> ReportTable:
    """By the day the course was completed."""
    return ReportTable(
        fields=[
            "training_id",
            "carer_reference",
            "course",
            "completed_on",
            "expires_on",
            "days_short",
        ],
        rows=[
            (
                row.training_id,
                row.carer_reference,
                row.course,
                row.completed_on.isoformat(),
                row.expires_on.isoformat(),
                row.days_short,
            )
            for row in report.rows
        ],
        headings=["Completed", "Expires", "Carer", "Course", "Days short"],
        empty="Every course runs out on or after the day it was completed.",
        total=(
            f"{report.courses} courses across {report.carers} carers had already run out on "
            "the day they were completed"
        ),
        display_rows=[
            [
                row.completed_on.isoformat(),
                row.expires_on.isoformat(),
                row.carer_reference,
                row.course,
                str(row.days_short),
            ]
            for row in report.rows
        ],
    )
