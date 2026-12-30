"""Whether each client gets the visits their plan asks for, as a table and a file."""

from __future__ import annotations

from collections.abc import Sequence

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.visit_frequency import ClientFrequency


def visit_frequency_text(rows: Sequence[ClientFrequency]) -> str:
    """Each client's promised and delivered visits, the least served first."""
    body = listing(
        rows,
        "No active client has a plan in the window.",
        ["Client", "Planned visits", "Delivered", "Delivered"],
        lambda row: [
            row.client_reference,
            str(row.planned_visits),
            str(row.delivered_visits),
            f"{row.delivered_bp / 100:.1f}%",
        ],
    )
    planned = sum(row.planned_visits for row in rows)
    delivered = sum(row.delivered_visits for row in rows)
    share = (delivered * 10_000) // planned if planned else 0
    return f"{body}\n  {delivered} of {planned} visits delivered ({share / 100:.1f}%)"


def visit_frequency_csv(rows: Sequence[ClientFrequency]) -> str:
    """The same rows as a file, one client each."""
    return csv_text(
        ["client", "planned_visits", "delivered_visits", "delivered_percent"],
        [
            [
                row.client_reference,
                str(row.planned_visits),
                str(row.delivered_visits),
                f"{row.delivered_bp / 100:.2f}",
            ]
            for row in rows
        ],
    )
