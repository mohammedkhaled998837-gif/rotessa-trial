"""Visits on lapsed training, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.visit_with_lapsed_training import VisitWithLapsedTrainingReport


def visit_with_lapsed_training_text(report: VisitWithLapsedTrainingReport) -> str:
    """The earliest first."""
    body = listing(
        report.rows,
        "Every delivered visit ran on training that was still in date.",
        ["Carer", "Client", "Day", "Course", "Expired", "Days"],
        lambda row: [
            row.carer_reference,
            row.client_reference,
            row.visit_date.isoformat(),
            row.course,
            row.expired_on.isoformat(),
            str(row.days_lapsed),
        ],
    )
    return (
        f"{body}\n  {report.lapses} delivered visits ran on training that had expired, across "
        f"{report.carers} carers, out of {report.visits} visits in the window"
    )


def visit_with_lapsed_training_csv(report: VisitWithLapsedTrainingReport) -> str:
    """The same rows as a file."""
    return csv_text(
        [
            "visit_id",
            "carer_reference",
            "client_reference",
            "visit_date",
            "course",
            "expired_on",
            "days_lapsed",
        ],
        [
            [
                row.visit_id,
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
