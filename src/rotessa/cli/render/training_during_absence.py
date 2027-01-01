"""Courses recorded on a day the carer was away."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.training_during_absence import TrainingDuringAbsenceReport


def training_during_absence_table(report: TrainingDuringAbsenceReport) -> ReportTable:
    """By the day the course was completed."""
    return ReportTable(
        fields=[
            "training_id",
            "carer_reference",
            "course",
            "completed_on",
            "starts_on",
            "ends_on",
            "kind",
        ],
        rows=[
            (
                row.training_id,
                row.carer_reference,
                row.course,
                row.completed_on.isoformat(),
                row.starts_on.isoformat(),
                row.ends_on.isoformat(),
                row.kind,
            )
            for row in report.rows
        ],
        headings=["Completed", "Carer", "Course", "Away from", "To", "Kind"],
        empty="No course is recorded on a day the carer was away.",
        total=(
            f"{report.courses} courses across {report.carers} carers are recorded on a day "
            "the carer was away"
        ),
        display_rows=[
            [
                row.completed_on.isoformat(),
                row.carer_reference,
                row.course,
                row.starts_on.isoformat(),
                row.ends_on.isoformat(),
                row.kind,
            ]
            for row in report.rows
        ],
    )
