"""What an hour of paid care cost, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.pay_rate_trend import PayRateTrend


def pay_rate_trend_text(trend: PayRateTrend) -> str:
    """Each month's pay, the hours it paid for and the rate that came out of it."""
    body = listing(
        trend.months,
        "No months in the window.",
        ["Month", "Lines", "Hours", "Pay", "An hour"],
        lambda month: [
            month.month_start.isoformat()[:7],
            str(month.lines),
            f"{month.minutes // 60}.{month.minutes % 60:02d}",
            money(month.amount_cents),
            "-" if month.minutes == 0 else money(month.rate_cents),
        ],
    )
    return f"{body}\n  {money(trend.amount_cents)} of pay, {money(trend.rate_cents)} an hour"


def pay_rate_trend_csv(trend: PayRateTrend) -> str:
    """The same rows as a file, one month each."""
    return csv_text(
        ["month", "lines", "minutes", "amount_cents", "rate_cents"],
        [
            [
                month.month_start.isoformat()[:7],
                str(month.lines),
                str(month.minutes),
                str(month.amount_cents),
                str(month.rate_cents),
            ]
            for month in trend.months
        ],
    )
