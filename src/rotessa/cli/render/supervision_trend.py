"""How many supervision conversations happened a month, as a table and a file."""

from __future__ import annotations

from collections.abc import Sequence

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.supervision_trend import SupervisionMonth


def supervision_trend_text(rows: Sequence[SupervisionMonth]) -> str:
    """Each month's conversations and the carers they covered, earliest first."""
    body = listing(
        rows,
        "No months in the window.",
        ["Month", "Conversations", "Carers"],
        lambda row: [row.month_start.isoformat()[:7], str(row.conversations), str(row.carers)],
    )
    return f"{body}\n  {sum(row.conversations for row in rows)} conversations in the window"


def supervision_trend_csv(rows: Sequence[SupervisionMonth]) -> str:
    """The same rows as a file, one month each."""
    return csv_text(
        ["month", "conversations", "carers"],
        [
            [row.month_start.isoformat()[:7], str(row.conversations), str(row.carers)]
            for row in rows
        ],
    )
