"""How long carers wait to be paid, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.pay_lag import PayLag


def pay_lag_text(report: PayLag) -> str:
    """Each month's runs, how many were paid and how long they took."""
    body = listing(
        report.months,
        "No months in the window.",
        ["Month", "Runs", "Paid", "Unpaid", "Days to pay"],
        lambda month: [
            month.month_start.isoformat()[:7],
            str(month.runs),
            str(month.paid),
            str(month.unpaid),
            "-" if month.paid == 0 else str(month.average_days),
        ],
    )
    return f"{body}\n  {report.unpaid} runs unpaid, {report.average_days} days on average"


def pay_lag_csv(report: PayLag) -> str:
    """The same rows as a file, one month each."""
    return csv_text(
        ["month", "runs", "paid", "unpaid", "average_days"],
        [
            [
                month.month_start.isoformat()[:7],
                str(month.runs),
                str(month.paid),
                str(month.unpaid),
                str(month.average_days),
            ]
            for month in report.months
        ],
    )
