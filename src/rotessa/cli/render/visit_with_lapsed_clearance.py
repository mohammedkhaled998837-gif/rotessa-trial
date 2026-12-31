"""Visits on lapsed clearances, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.credentials import label
from rotessa.domain.visit_with_lapsed_clearance import VisitWithLapsedClearanceReport


def visit_with_lapsed_clearance_text(report: VisitWithLapsedClearanceReport) -> str:
    """The earliest first."""
    body = listing(
        report.rows,
        "Every delivered visit ran on a clearance that was still in date.",
        ["Carer", "Client", "Day", "Clearance", "Expired", "Days"],
        lambda row: [
            row.carer_reference,
            row.client_reference,
            row.visit_date.isoformat(),
            label(row.kind),
            row.expired_on.isoformat(),
            str(row.days_lapsed),
        ],
    )
    return (
        f"{body}\n  {report.lapses} delivered visits ran on a clearance that had expired, across "
        f"{report.carers} carers, out of {report.visits} visits in the window"
    )


def visit_with_lapsed_clearance_csv(report: VisitWithLapsedClearanceReport) -> str:
    """The same rows as a file."""
    return csv_text(
        [
            "visit_id",
            "carer_reference",
            "client_reference",
            "visit_date",
            "kind",
            "expired_on",
            "days_lapsed",
        ],
        [
            [
                row.visit_id,
                row.carer_reference,
                row.client_reference,
                row.visit_date.isoformat(),
                row.kind,
                row.expired_on.isoformat(),
                str(row.days_lapsed),
            ]
            for row in report.rows
        ],
    )
