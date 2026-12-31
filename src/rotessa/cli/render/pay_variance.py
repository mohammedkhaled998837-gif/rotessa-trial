"""What a pay run paid for against the care delivered, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money, signed_hours
from rotessa.cli.render.collection import csv_text
from rotessa.domain.pay_variance import PayVariance


def pay_variance_text(report: PayVariance) -> str:
    """Each run's period, the minutes paid for and the care behind them."""
    body = listing(
        report.rows,
        "Every pay run matched the care behind it.",
        ["Carer", "Period", "Paid", "Delivered", "Over", "Worth"],
        lambda row: [
            f"{row.carer_name} ({row.carer_reference})",
            f"{row.period_start.isoformat()} to {row.period_end.isoformat()}",
            signed_hours(row.paid_minutes),
            signed_hours(row.delivered_minutes),
            signed_hours(row.gap_minutes),
            money(row.gap_cents),
        ],
    )
    return (
        f"{body}\n  {signed_hours(report.gap_minutes)} hours paid beyond the care behind them, "
        f"{money(report.gap_cents)} of pay"
    )


def pay_variance_csv(report: PayVariance) -> str:
    """The same rows as a file, one run each."""
    return csv_text(
        [
            "carer_reference",
            "carer_name",
            "period_start",
            "period_end",
            "paid_minutes",
            "delivered_minutes",
            "gap_minutes",
            "amount_cents",
            "delivered_cents",
            "gap_cents",
        ],
        [
            [
                row.carer_reference,
                row.carer_name,
                row.period_start.isoformat(),
                row.period_end.isoformat(),
                str(row.paid_minutes),
                str(row.delivered_minutes),
                str(row.gap_minutes),
                str(row.amount_cents),
                str(row.delivered_cents),
                str(row.gap_cents),
            ]
            for row in report.rows
        ],
    )
