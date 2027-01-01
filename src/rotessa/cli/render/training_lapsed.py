"""Lapsed carer courses, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.training_lapsed import TrainingLapsed


def training_lapsed_table(report: TrainingLapsed) -> ReportTable:
    """Every lapsed course, the longest lapsed first."""
    return ReportTable(
        fields=["carer_reference", "course", "expired_on", "lapsed_days"],
        rows=[
            (
                row.carer_reference,
                row.course,
                row.expired_on.isoformat(),
                row.lapsed_days,
            )
            for row in report.rows
        ],
        headings=["Carer", "Course", "Ran out", "Lapsed"],
        empty="No carer course has run out as of that day.",
        total=(
            f"{report.courses} courses have run out for {report.carers} carers as of "
            f"{report.as_of.isoformat()}, the longest by {report.longest_days} days"
        ),
        display_rows=[
            [
                row.carer_reference,
                row.course,
                row.expired_on.isoformat(),
                f"{row.lapsed_days}d",
            ]
            for row in report.rows
        ],
    )
