"""Weeks of rota never sent to the carers, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.rota_unpublished import RotaUnpublished


def rota_unpublished_text(report: RotaUnpublished) -> str:
    """The soonest week first."""
    body = listing(
        report.rows,
        "Every week ahead has been published.",
        ["Week", "To", "Visits", "Unassigned"],
        lambda row: [
            row.week_start.isoformat(),
            row.week_end.isoformat(),
            str(row.visits),
            str(row.unassigned),
        ],
    )
    return f"{body}\n  {report.weeks} weeks ahead are unpublished, {report.visits} visits"


def rota_unpublished_csv(report: RotaUnpublished) -> str:
    """The same rows as a file."""
    return csv_text(
        ["week_start", "week_end", "visits", "unassigned"],
        [
            [
                row.week_start.isoformat(),
                row.week_end.isoformat(),
                str(row.visits),
                str(row.unassigned),
            ]
            for row in report.rows
        ],
    )
