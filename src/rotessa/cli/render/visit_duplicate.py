"""Visits on the rota twice, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.timeframe import format_clock
from rotessa.domain.visit_duplicate import VisitDuplicate


def visit_duplicate_text(report: VisitDuplicate) -> str:
    """The earliest first."""
    body = listing(
        report.rows,
        "No client is on the rota twice at the same time.",
        ["Client", "Day", "Window", "Visits", "Minutes"],
        lambda row: [
            row.client_reference,
            row.visit_date.isoformat(),
            f"{format_clock(row.start_minute)}-{format_clock(row.end_minute)}",
            str(row.visits),
            str(row.minutes),
        ],
    )
    return (
        f"{body}\n  {report.groups} client-day-windows are claimed by more than one visit, "
        f"{report.extra_visits} visits more than there should be, {report.minutes} minutes"
    )


def visit_duplicate_csv(report: VisitDuplicate) -> str:
    """The same rows as a file."""
    return csv_text(
        ["client_reference", "visit_date", "start", "end", "visits", "minutes"],
        [
            [
                row.client_reference,
                row.visit_date.isoformat(),
                format_clock(row.start_minute),
                format_clock(row.end_minute),
                str(row.visits),
                str(row.minutes),
            ]
            for row in report.rows
        ],
    )
