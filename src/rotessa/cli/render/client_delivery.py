"""What each client's plan asks for against what arrived, as a table and as a file."""

from __future__ import annotations

from collections.abc import Sequence

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.client_delivery import ClientDelivery


def client_delivery_text(rows: Sequence[ClientDelivery]) -> str:
    """Each client's planned and delivered minutes, the worst served first."""
    body = listing(
        rows,
        "No active client has a plan in the window.",
        ["Client", "Planned", "Delivered", "Missing", "Delivery"],
        lambda row: [
            row.client_reference,
            str(row.planned_minutes),
            str(row.delivered_minutes),
            str(row.missing_minutes),
            f"{row.delivery_bp / 100:.1f}%",
        ],
    )
    planned = sum(row.planned_minutes for row in rows)
    delivered = sum(row.delivered_minutes for row in rows)
    share = (delivered * 10_000) // planned if planned else 0
    return f"{body}\n  {delivered} of {planned} minutes delivered ({share / 100:.1f}%)"


def client_delivery_csv(rows: Sequence[ClientDelivery]) -> str:
    """The same rows as a file, one client each."""
    return csv_text(
        ["client", "planned_minutes", "delivered_minutes", "missing_minutes", "delivery_percent"],
        [
            [
                row.client_reference,
                str(row.planned_minutes),
                str(row.delivered_minutes),
                str(row.missing_minutes),
                f"{row.delivery_bp / 100:.2f}",
            ]
            for row in rows
        ],
    )
