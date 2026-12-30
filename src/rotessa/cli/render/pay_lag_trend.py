"""How long carers waited for their money, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.pay_lag_trend import PayLagTrend


def _average(value: float | None) -> str:
    """An average wait in days, or a dash when nothing was paid."""
    return "-" if value is None else f"{value:.1f}"


def pay_lag_trend_text(report: PayLagTrend) -> str:
    """The months of the window and the wait each carried."""
    body = listing(
        report.months,
        "No pay was run in the window.",
        ["Month", "Periods", "Paid", "Average wait", "Longest wait", "Change in unpaid pay"],
        lambda month: [
            month.month_start.isoformat()[:7],
            str(month.lines),
            str(month.paid),
            _average(month.average_wait),
            f"{month.longest_wait}d",
            money(month.unpaid_cents),
        ],
    )
    return (
        f"{body}\n  the longest wait was {report.longest_wait} days, "
        f"change in unpaid pay {money(report.unpaid_cents)}"
    )


def pay_lag_trend_csv(report: PayLagTrend) -> str:
    """The same months as a file."""
    return csv_text(
        [
            "month",
            "lines",
            "paid",
            "average_wait_days",
            "longest_wait_days",
            "unpaid",
            "unpaid_cents",
        ],
        [
            [
                month.month_start.isoformat()[:7],
                str(month.lines),
                str(month.paid),
                "" if month.average_wait is None else f"{month.average_wait:.1f}",
                str(month.longest_wait),
                str(month.unpaid),
                str(month.unpaid_cents),
            ]
            for month in report.months
        ],
    )
