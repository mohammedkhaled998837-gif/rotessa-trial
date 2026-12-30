"""What each carer is owed, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.pay_owed import PayOwed


def pay_owed_text(report: PayOwed) -> str:
    """Each carer's unpaid pay, the most owed first."""
    body = listing(
        report.rows,
        "No carer is owed anything as of that day.",
        ["Carer", "Periods", "Hours", "Owed", "Oldest period", "Waiting"],
        lambda row: [
            row.carer_reference,
            str(row.periods),
            f"{row.minutes // 60}.{row.minutes % 60:02d}",
            money(row.owed_cents),
            row.oldest_period_end.isoformat(),
            f"{row.waiting_days}d",
        ],
    )
    return (
        f"{body}\n  {money(report.owed_cents)} owed to {report.carers} carers as of "
        f"{report.as_of.isoformat()}, the longest wait {report.longest_wait} days"
    )


def pay_owed_csv(report: PayOwed) -> str:
    """The same rows as a file."""
    return csv_text(
        [
            "carer_reference",
            "periods",
            "minutes",
            "owed_cents",
            "oldest_period_end",
            "waiting_days",
        ],
        [
            [
                row.carer_reference,
                str(row.periods),
                str(row.minutes),
                str(row.owed_cents),
                row.oldest_period_end.isoformat(),
                str(row.waiting_days),
            ]
            for row in report.rows
        ],
    )
