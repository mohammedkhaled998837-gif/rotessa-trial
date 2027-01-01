"""Visits on lapsed training, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.visit_with_lapsed_training import VisitWithLapsedTrainingReport


def visit_with_lapsed_training_table(report: VisitWithLapsedTrainingReport) -> ReportTable:
    """The earliest first."""
    return ReportTable(
        fields=[
            "visit_id",
            "carer_reference",
            "client_reference",
            "visit_date",
            "course",
            "expired_on",
            "days_lapsed",
        ],
        rows=[
            (
                row.visit_id,
                row.carer_reference,
                row.client_reference,
                row.visit_date.isoformat(),
                row.course,
                row.expired_on.isoformat(),
                row.days_lapsed,
            )
            for row in report.rows
        ],
        headings=["Carer", "Client", "Day", "Course", "Expired", "Days"],
        empty="Every delivered visit ran on training that was still in date.",
        total=(
            f"{report.lapses} delivered visits ran on training that had expired, across "
            f"{report.carers} carers, out of {report.visits} visits in the window"
        ),
        display_rows=[
            [
                row.carer_reference,
                row.client_reference,
                row.visit_date.isoformat(),
                row.course,
                row.expired_on.isoformat(),
                str(row.days_lapsed),
            ]
            for row in report.rows
        ],
    )
