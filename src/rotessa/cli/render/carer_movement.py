"""Who joined the team, month by month, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.carer_movement import CarerMovement


def carer_movement_text(report: CarerMovement) -> str:
    """Each month's joiners and the team at its end."""
    body = listing(
        report.rows,
        "No months in the window.",
        ["Month", "Joined", "On books"],
        lambda row: [row.month_start.isoformat()[:7], str(row.joined), str(row.on_books)],
    )
    return (
        f"{body}\n  {report.joined} carers joined in the window; "
        f"{report.active} are active today and {report.inactive} are not"
    )


def carer_movement_csv(report: CarerMovement) -> str:
    """The same rows as a file, one month each."""
    return csv_text(
        ["month", "joined", "on_books"],
        [
            [row.month_start.isoformat()[:7], str(row.joined), str(row.on_books)]
            for row in report.rows
        ],
    )
