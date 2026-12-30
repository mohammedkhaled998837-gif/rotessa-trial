"""What an hour of each contract leaves, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.funder_hour_margin import FunderHourMargin


def _hours(minutes: int) -> str:
    """Minutes as hours and minutes, the way a rota is read."""
    return f"{minutes // 60}.{minutes % 60:02d}"


def funder_hour_margin_text(report: FunderHourMargin) -> str:
    """Each contract's hour: what it paid, what the care cost and what was left."""
    body = listing(
        report.rows,
        "No contract had care delivered in the window.",
        ["Contract", "Hours", "Billed", "Pay", "An hour"],
        lambda row: [
            row.funder_reference,
            _hours(row.delivered_minutes),
            "-" if row.billed_per_hour_cents is None else money(row.billed_per_hour_cents),
            "-" if row.paid_per_hour_cents is None else money(row.paid_per_hour_cents),
            "-" if row.margin_per_hour_cents is None else money(row.margin_per_hour_cents),
        ],
    )
    across = report.margin_per_hour_cents
    return (
        f"{body}\n  {_hours(report.delivered_minutes)} hours across the contracts, "
        f"{'-' if across is None else money(across)} an hour across the window"
    )


def funder_hour_margin_csv(report: FunderHourMargin) -> str:
    """The same rows as a file, one contract each."""
    return csv_text(
        [
            "funder_reference",
            "delivered_minutes",
            "billed_cents",
            "pay_cents",
            "margin_cents",
            "billed_per_hour_cents",
            "paid_per_hour_cents",
            "margin_per_hour_cents",
        ],
        [
            [
                row.funder_reference,
                str(row.delivered_minutes),
                str(row.billed_cents),
                str(row.pay_cents),
                str(row.margin_cents),
                "" if row.billed_per_hour_cents is None else str(row.billed_per_hour_cents),
                "" if row.paid_per_hour_cents is None else str(row.paid_per_hour_cents),
                "" if row.margin_per_hour_cents is None else str(row.margin_per_hour_cents),
            ]
            for row in report.rows
        ],
    )
