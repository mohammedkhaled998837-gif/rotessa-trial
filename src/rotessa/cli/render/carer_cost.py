"""What each carer costs an hour of delivered care, as a table and as a file."""

from __future__ import annotations

from collections.abc import Sequence

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.billing import decimal_cents
from rotessa.cli.render.collection import csv_text
from rotessa.domain.carer_cost import CarerCost


def carer_cost_text(rows: Sequence[CarerCost]) -> str:
    """Each carer's pay, the care they delivered, and the hour that came out of it."""
    return listing(
        rows,
        "No carer was paid or delivered care in the window.",
        ["Carer", "Pay", "Visits", "Minutes", "Cost per hour"],
        lambda row: [
            row.carer_reference,
            money(row.cost_cents),
            str(row.visits),
            str(row.delivered_minutes),
            money(row.cost_per_hour_cents) if row.delivered_minutes else "-",
        ],
    )


def carer_cost_csv(rows: Sequence[CarerCost]) -> str:
    """The same rows as a file, one carer each."""
    return csv_text(
        ["carer", "cost", "visits", "delivered_minutes", "cost_per_hour"],
        [
            [
                row.carer_reference,
                decimal_cents(row.cost_cents),
                str(row.visits),
                str(row.delivered_minutes),
                decimal_cents(row.cost_per_hour_cents),
            ]
            for row in rows
        ],
    )
