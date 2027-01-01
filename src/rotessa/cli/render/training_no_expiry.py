"""Courses with no expiry date, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.training_no_expiry import TrainingNoExpiry


def training_no_expiry_table(report: TrainingNoExpiry) -> ReportTable:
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
        empty="Every course carries an expiry date.",
        total=(f"{report.courses} courses on {report.carers} carers carry no expiry date"),
    )
