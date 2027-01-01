"""Certificates with impossible dates, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.training_impossible_dates import TrainingImpossibleDates


def training_impossible_dates_table(report: TrainingImpossibleDates) -> ReportTable:
    """The earliest first."""
    return ReportTable(
        fields=[
            "training_id",
            "carer_reference",
            "course",
            "completed_on",
            "expires_on",
            "problem",
        ],
        rows=[
            (
                row.training_id,
                row.carer_reference,
                row.course,
                row.completed_on.isoformat(),
                "" if row.expires_on is None else row.expires_on.isoformat(),
                row.what_is_wrong,
            )
            for row in report.rows
        ],
        headings=["Carer", "Course", "Earned", "Expires", "What is wrong"],
        empty="Every certificate is earned before it expires, and none of them in the future.",
        total=(
            f"{report.records} certificates across {report.carers} carers carry a date that "
            f"cannot be true, read as of {report.as_of.isoformat()}"
        ),
        display_rows=[
            [
                row.carer_reference,
                row.course,
                row.completed_on.isoformat(),
                "" if row.expires_on is None else row.expires_on.isoformat(),
                row.what_is_wrong,
            ]
            for row in report.rows
        ],
    )
