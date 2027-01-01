"""Carer courses due soon, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.training_due import TrainingDue


def training_due_table(report: TrainingDue) -> ReportTable:
    """Every course due inside the horizon, the soonest first."""
    return ReportTable(
        fields=["carer_reference", "course", "expires_on", "days_left"],
        rows=[
            (
                row.carer_reference,
                row.course,
                row.expires_on.isoformat(),
                row.days_left,
            )
            for row in report.rows
        ],
        headings=["Carer", "Course", "Runs out", "Days left"],
        empty=f"No course runs out in the next {report.horizon_days} days.",
        total=(
            f"{report.courses} courses run out for {report.carers} carers inside "
            f"{report.horizon_days} days of {report.as_of.isoformat()}"
        ),
    )
