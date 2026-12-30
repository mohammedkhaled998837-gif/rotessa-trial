"""What arrived against what was still owed, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.cash_variance import CashVariance


def cash_variance_text(report: CashVariance) -> str:
    """Each month's still-owed money, the money that arrived and the gap."""
    body = listing(
        report.months,
        "No months in the window.",
        ["Month", "Still due", "Received", "Gap"],
        lambda month: [
            month.month_start.isoformat()[:7],
            money(month.still_due_cents),
            money(month.received_cents),
            money(month.gap_cents),
        ],
    )
    return (
        f"{body}\n  {money(report.received_cents)} received against "
        f"{money(report.still_due_cents)} still owed"
    )


def cash_variance_csv(report: CashVariance) -> str:
    """The same rows as a file, one month each."""
    return csv_text(
        ["month", "still_due_cents", "received_cents", "gap_cents", "gap_bp"],
        [
            [
                month.month_start.isoformat()[:7],
                str(month.still_due_cents),
                str(month.received_cents),
                str(month.gap_cents),
                str(month.gap_bp),
            ]
            for month in report.months
        ],
    )
