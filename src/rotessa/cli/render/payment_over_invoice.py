"""Invoices that took more than they ask for, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.payment_over_invoice import PaymentOverInvoiceReport


def payment_over_invoice_text(report: PaymentOverInvoiceReport) -> str:
    """By invoice."""
    body = listing(
        report.rows,
        "Every invoice takes no more than it asks for.",
        ["Invoice", "Funder", "Total", "Received", "Excess"],
        lambda row: [
            row.number,
            row.funder_reference,
            money(row.total_cents),
            money(row.received_cents),
            money(row.excess_cents),
        ],
    )
    return (
        f"{body}\n  {report.invoices} invoices across {report.funders} funders took "
        f"{money(report.excess_cents)} more than they ask for"
    )


def payment_over_invoice_csv(report: PaymentOverInvoiceReport) -> str:
    """The same rows as a file."""
    return csv_text(
        [
            "invoice_id",
            "number",
            "funder_reference",
            "total_cents",
            "received_cents",
            "excess_cents",
        ],
        [
            [
                row.invoice_id,
                row.number,
                row.funder_reference,
                str(row.total_cents),
                str(row.received_cents),
                str(row.excess_cents),
            ]
            for row in report.rows
        ],
    )
