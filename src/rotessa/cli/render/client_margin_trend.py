"""What each client made, month by month, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.client_margin_trend import ClientMarginTrend


def client_margin_trend_text(trend: ClientMarginTrend) -> str:
    """Each month's clients, the worst margin first within the month."""
    body = listing(
        trend.rows,
        "No billing or delivered care in the window.",
        ["Month", "Client", "Billed", "Pay", "Margin"],
        lambda row: [
            row.month_start.isoformat()[:7],
            row.client_reference,
            money(row.billed_cents),
            money(row.pay_cents),
            money(row.margin_cents),
        ],
    )
    return f"{body}\n  {money(trend.margin_cents)} of margin across the window"


def client_margin_trend_csv(trend: ClientMarginTrend) -> str:
    """The same rows as a file, one client and month each."""
    return csv_text(
        ["month", "client", "billed_cents", "pay_cents", "margin_cents"],
        [
            [
                row.month_start.isoformat()[:7],
                row.client_reference,
                str(row.billed_cents),
                str(row.pay_cents),
                str(row.margin_cents),
            ]
            for row in trend.rows
        ],
    )
