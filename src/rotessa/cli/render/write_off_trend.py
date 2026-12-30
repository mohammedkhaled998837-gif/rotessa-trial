"""What was given up on, month by month, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.write_off_trend import WriteOffTrend


def write_off_trend_text(report: WriteOffTrend) -> str:
    """Each month's write-offs, one line each."""
    body = listing(
        report.rows,
        "Nothing was written off in the window.",
        ["Month", "Balances", "Given up"],
        lambda row: [
            row.month_start.isoformat()[:7],
            str(row.balances),
            money(row.amount_cents),
        ],
    )
    return f"{body}\n  {money(report.amount_cents)} given up across {report.balances} balances"


def write_off_trend_csv(report: WriteOffTrend) -> str:
    """The same rows as a file, one month each."""
    return csv_text(
        ["month", "balances", "amount_cents"],
        [
            [row.month_start.isoformat()[:7], str(row.balances), str(row.amount_cents)]
            for row in report.rows
        ],
    )
