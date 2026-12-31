"""The contracted hours against the delivered ones, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, percent, signed_hours
from rotessa.cli.render.collection import csv_text
from rotessa.domain.carer_hours_gap import CarerHoursGap


def carer_hours_gap_text(report: CarerHoursGap) -> str:
    """Each month's contracted hours, the hours delivered and the gap."""
    body = listing(
        report.rows,
        "No months in the window.",
        ["Month", "Contracted", "Delivered", "Gap", "Short"],
        lambda row: [
            row.month_start.isoformat()[:7],
            signed_hours(row.contracted_minutes),
            signed_hours(row.delivered_minutes),
            signed_hours(row.gap_minutes),
            percent(row.gap_bp),
        ],
    )
    return f"{body}\n  {signed_hours(report.gap_minutes)} hours between the promise and the work"


def carer_hours_gap_csv(report: CarerHoursGap) -> str:
    """The same rows as a file, one month each."""
    return csv_text(
        ["month", "contracted_minutes", "delivered_minutes", "gap_minutes", "gap_bp"],
        [
            [
                row.month_start.isoformat()[:7],
                str(row.contracted_minutes),
                str(row.delivered_minutes),
                str(row.gap_minutes),
                str(row.gap_bp),
            ]
            for row in report.rows
        ],
    )
