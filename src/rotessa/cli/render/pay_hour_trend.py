"""What the agency paid an hour, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.pay_hour_trend import PayHourTrend


def _hours(minutes: int) -> str:
    """Minutes as hours and minutes, the way a rota is read."""
    sign = "-" if minutes < 0 else ""
    return f"{sign}{abs(minutes) // 60}.{abs(minutes) % 60:02d}"


def pay_hour_trend_text(report: PayHourTrend) -> str:
    """The months of the window and the hour behind each."""
    body = listing(
        report.months,
        "No pay was run in the window.",
        ["Month", "Hours", "Paid hours", "Pay", "An hour", "Change in unpaid pay"],
        lambda month: [
            month.month_start.isoformat()[:7],
            _hours(month.minutes),
            _hours(month.paid_minutes),
            money(month.amount_cents),
            "-" if month.rate_cents is None else money(month.rate_cents),
            money(month.unpaid_cents),
        ],
    )
    change = money(report.unpaid_cents)
    return f"{body}\n  {money(report.paid_cents)} paid, change in unpaid pay {change}"


def pay_hour_trend_csv(report: PayHourTrend) -> str:
    """The same months as a file."""
    return csv_text(
        [
            "month",
            "minutes",
            "paid_minutes",
            "amount_cents",
            "paid_cents",
            "rate_cents",
            "unpaid_cents",
        ],
        [
            [
                month.month_start.isoformat()[:7],
                str(month.minutes),
                str(month.paid_minutes),
                str(month.amount_cents),
                str(month.paid_cents),
                "" if month.rate_cents is None else str(month.rate_cents),
                str(month.unpaid_cents),
            ]
            for month in report.months
        ],
    )
