"""What the agency gave back, month by month, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.credit_trend import CreditTrend


def credit_trend_text(trend: CreditTrend) -> str:
    """Each month's credit notes against the billing they came out of."""
    body = listing(
        trend.months,
        "No months in the window.",
        ["Month", "Notes", "Credited", "Billed with tax", "Share"],
        lambda month: [
            month.month_start.isoformat()[:7],
            str(month.notes),
            money(month.credited_cents),
            money(month.billed_cents),
            f"{month.share_bp / 100:.1f}%",
        ],
    )
    return f"{body}\n  {money(trend.credited_cents)} credited across {trend.notes} notes"


def credit_trend_csv(trend: CreditTrend) -> str:
    """The same rows as a file, one month each."""
    return csv_text(
        ["month", "notes", "credited_cents", "billed_cents", "share_bp"],
        [
            [
                month.month_start.isoformat()[:7],
                str(month.notes),
                str(month.credited_cents),
                str(month.billed_cents),
                str(month.share_bp),
            ]
            for month in trend.months
        ],
    )
