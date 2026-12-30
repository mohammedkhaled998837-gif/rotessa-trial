"""The roster rolled forward, as a table and as a file."""

from __future__ import annotations

from collections.abc import Sequence

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.roster_movement import ClientMonth


def client_movement_text(months: Sequence[ClientMonth]) -> str:
    """Who was on the books, what moved, and who is left at the end of each month."""
    body = listing(
        months,
        "No months in the window.",
        ["Month", "Opening", "Started", "Ended", "Closing"],
        lambda month: [
            month.month_start.isoformat()[:7],
            str(month.opening),
            str(month.started),
            str(month.ended),
            str(month.closing),
        ],
    )
    if not months:
        return body
    return f"{body}\n  closed {months[-1].closing} clients"


def client_movement_csv(months: Sequence[ClientMonth]) -> str:
    """The same months as a file, one row each."""
    return csv_text(
        ["month", "opening", "started", "ended", "closing"],
        [
            [
                month.month_start.isoformat()[:7],
                str(month.opening),
                str(month.started),
                str(month.ended),
                str(month.closing),
            ]
            for month in months
        ],
    )
