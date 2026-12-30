"""Which funder's money arrives, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.funder_cash_trend import FunderCashTrend


def funder_cash_trend_text(trend: FunderCashTrend) -> str:
    """Each month's receipts, the largest funder first."""
    body = listing(
        trend.rows,
        "No money received in the window.",
        ["Month", "Funder", "Received"],
        lambda row: [
            row.month_start.isoformat()[:7],
            row.funder_reference,
            money(row.amount_cents),
        ],
    )
    return (
        f"{body}\n  {money(trend.amount_cents)} received from {trend.funders} funders in the window"
    )


def funder_cash_trend_csv(trend: FunderCashTrend) -> str:
    """The same rows as a file, one month and funder each."""
    return csv_text(
        ["month", "funder", "amount_cents"],
        [
            [row.month_start.isoformat()[:7], row.funder_reference, str(row.amount_cents)]
            for row in trend.rows
        ],
    )
