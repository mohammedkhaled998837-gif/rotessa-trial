"""Refunds sent back against a void invoice."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.refund_on_void_invoice import RefundOnVoidInvoiceReport


def refund_on_void_invoice_text(report: RefundOnVoidInvoiceReport) -> str:
    """By the day the money went back."""
    body = listing(
        report.rows,
        "No unmatched refunds on withdrawn invoices.",
        ["Refunded", "Invoice", "Funder", "Amount", "Reason"],
        lambda row: [
            row.refunded_on.isoformat(),
            row.number,
            row.funder_reference,
            money(row.amount_cents),
            row.reason,
        ],
    )
    return (
        f"{body}\n  {report.refunds} refunds worth {money(report.amount_cents)} went back against "
        "an invoice that was voided"
    )


def refund_on_void_invoice_csv(report: RefundOnVoidInvoiceReport) -> str:
    """The same rows as a file."""
    return csv_text(
        ["refund_id", "number", "funder_reference", "amount_cents", "refunded_on", "reason"],
        [
            [
                row.refund_id,
                row.number,
                row.funder_reference,
                str(row.amount_cents),
                row.refunded_on.isoformat(),
                row.reason,
            ]
            for row in report.rows
        ],
    )
