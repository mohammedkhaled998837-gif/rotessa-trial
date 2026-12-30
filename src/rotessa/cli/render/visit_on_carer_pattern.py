"""Visits booked on a carer's never-work day, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.visit_on_carer_pattern import VisitOnCarerPattern


def visit_on_carer_pattern_text(report: VisitOnCarerPattern) -> str:
    """The earliest first."""
    body = listing(
        report.rows,
        "No visit is booked on a day its carer never works.",
        ["Carer", "Client", "Day", "Weekday", "Why not"],
        lambda row: [
            row.carer_reference,
            row.client_reference,
            row.visit_date.isoformat(),
            row.weekday,
            row.note,
        ],
    )
    return (
        f"{body}\n  {report.visits} visits are booked on days their carer never works, across "
        f"{report.carers} carers"
    )


def visit_on_carer_pattern_csv(report: VisitOnCarerPattern) -> str:
    """The same rows as a file."""
    return csv_text(
        ["visit_id", "carer_reference", "client_reference", "visit_date", "weekday", "note"],
        [
            [
                row.visit_id,
                row.carer_reference,
                row.client_reference,
                row.visit_date.isoformat(),
                row.weekday,
                row.note,
            ]
            for row in report.rows
        ],
    )
