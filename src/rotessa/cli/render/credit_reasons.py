"""What came off the invoices by reason, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.credit_reasons import CreditReasons


def credit_reasons_text(report: CreditReasons) -> str:
    """Each month's reasons, biggest first."""
    body = listing(
        report.rows,
        "Nothing was taken off an invoice in the window.",
        ["Month", "Reason", "Notes", "Taken off", "Share of month"],
        lambda row: [
            row.month_start.isoformat()[:7],
            row.reason,
            str(row.notes),
            money(row.amount_cents),
            f"{row.share:.0%}",
        ],
    )
    return f"{body}\n  {money(report.amount_cents)} taken off across {report.reasons} reasons"


def credit_reasons_csv(report: CreditReasons) -> str:
    """The same rows as a file."""
    return csv_text(
        ["month", "reason", "notes", "amount_cents", "month_total_cents", "share"],
        [
            [
                row.month_start.isoformat()[:7],
                row.reason,
                str(row.notes),
                str(row.amount_cents),
                str(row.month_total_cents),
                f"{row.share:.3f}",
            ]
            for row in report.rows
        ],
    )
