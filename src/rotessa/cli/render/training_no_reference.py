"""Courses with no certificate number, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.training_no_reference import TrainingNoReference


def training_no_reference_table(report: TrainingNoReference) -> ReportTable:
    """By carer."""
    return ReportTable(
        fields=["carer_reference", "carer_name", "course", "completed_on"],
        rows=[
            (
                row.carer_reference,
                row.carer_name,
                row.course,
                row.completed_on.isoformat(),
            )
            for row in report.rows
        ],
        headings=["Carer", "Name", "Course", "Completed"],
        empty="Every course carries its certificate number.",
        total=(f"{report.courses} courses carry no certificate number"),
    )
