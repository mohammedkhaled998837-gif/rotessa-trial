"""What an hour of delivered care cost in pay, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.pay_per_delivered_hour import PayPerDeliveredHour


def pay_per_delivered_hour_text(report: PayPerDeliveredHour) -> str:
    """Each month's pay, the hours that reached a client and the hour it came to."""
    body = listing(
        report.months,
        "No months in the window.",
        ["Month", "Pay", "Delivered", "An hour"],
        lambda month: [
            month.month_start.isoformat()[:7],
            money(month.pay_cents),
            f"{month.delivered_minutes // 60}.{month.delivered_minutes % 60:02d}",
            "-" if month.cost_per_hour_cents is None else money(month.cost_per_hour_cents),
        ],
    )
    return f"{body}\n  {money(report.cost_per_hour_cents)} an hour of delivered care"


def pay_per_delivered_hour_csv(report: PayPerDeliveredHour) -> str:
    """The same rows as a file, one month each."""
    return csv_text(
        ["month", "pay_cents", "delivered_minutes", "cost_per_hour_cents"],
        [
            [
                month.month_start.isoformat()[:7],
                str(month.pay_cents),
                str(month.delivered_minutes),
                "" if month.cost_per_hour_cents is None else str(month.cost_per_hour_cents),
            ]
            for month in report.months
        ],
    )
