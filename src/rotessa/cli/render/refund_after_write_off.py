"""Refunds on written-off invoices, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.refund_after_write_off import RefundAfterWriteOffReport


def refund_after_write_off_text(report: RefundAfterWriteOffReport) -> str:
    """The earliest first."""
    body = listing(
        report.rows,
        "No money went back on an invoice that was written off.",
        ["Invoice", "Funder", "Sent", "Amount", "Reason"],
        lambda row: [
            row.invoice_reference,
            row.funder_reference,
            row.refunded_on.isoformat(),
            money(row.amount_cents),
            row.reason,
        ],
    )
    return (
        f"{body}\n  {report.refunds} refunds worth {money(report.amount_cents)} were sent on "
        "invoices that had already been written off"
    )


def refund_after_write_off_csv(report: RefundAfterWriteOffReport) -> str:
    """The same rows as a file."""
    return csv_text(
        ["refund_id", "invoice_reference", "funder_reference", "refunded_on", "amount", "reason"],
        [
            [
                row.refund_id,
                row.invoice_reference,
                row.funder_reference,
                row.refunded_on.isoformat(),
                f"{row.amount_cents / 100:.2f}",
                row.reason,
            ]
            for row in report.rows
        ],
    )
