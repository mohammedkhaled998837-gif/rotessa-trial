"""What each funder's hour was worth, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.funder_rate_trend import FunderRateTrend


def funder_rate_trend_text(trend: FunderRateTrend) -> str:
    """Each month's funders, their billed hours and the rate that came out of them."""
    body = listing(
        trend.rows,
        "No billing in the window.",
        ["Month", "Funder", "Hours", "Billed", "An hour"],
        lambda row: [
            row.month_start.isoformat()[:7],
            row.funder_reference,
            f"{row.minutes // 60}.{row.minutes % 60:02d}",
            money(row.amount_cents),
            money(row.rate_cents),
        ],
    )
    return f"{body}\n  {money(trend.rate_cents)} an hour across the window"


def funder_rate_trend_csv(trend: FunderRateTrend) -> str:
    """The same rows as a file, one month and funder each."""
    return csv_text(
        ["month", "funder", "minutes", "amount_cents", "rate_cents"],
        [
            [
                row.month_start.isoformat()[:7],
                row.funder_reference,
                str(row.minutes),
                str(row.amount_cents),
                str(row.rate_cents),
            ]
            for row in trend.rows
        ],
    )
