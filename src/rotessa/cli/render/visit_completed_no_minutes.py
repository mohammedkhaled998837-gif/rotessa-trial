"""Completed visits with no delivered minutes, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.visit_completed_no_minutes import VisitCompletedNoMinutes


def visit_completed_no_minutes_text(report: VisitCompletedNoMinutes) -> str:
    """By day."""
    body = listing(
        report.rows,
        "Every completed visit records what was delivered.",
        ["Day", "Carer", "Client", "Booked minutes"],
        lambda row: [
            row.visit_date.isoformat(),
            row.carer_reference,
            row.client_reference,
            str(row.minutes_booked),
        ],
    )
    return (
        f"{body}\n  {report.visits} completed visits worth {report.minutes} minutes across "
        f"{report.carers} carers record nothing as delivered"
    )


def visit_completed_no_minutes_csv(report: VisitCompletedNoMinutes) -> str:
    """The same rows as a file."""
    return csv_text(
        ["visit_id", "visit_date", "carer_reference", "client_reference", "minutes_booked"],
        [
            [
                row.visit_id,
                row.visit_date.isoformat(),
                row.carer_reference,
                row.client_reference,
                str(row.minutes_booked),
            ]
            for row in report.rows
        ],
    )
