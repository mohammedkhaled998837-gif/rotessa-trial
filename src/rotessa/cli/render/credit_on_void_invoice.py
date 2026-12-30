"""Credits on withdrawn invoices, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.credit_on_void_invoice import CreditOnVoid


def credit_on_void_invoice_text(report: CreditOnVoid) -> str:
    """The earliest first."""
    body = listing(
        report.rows,
        "No credit was issued against a withdrawn invoice.",
        ["Invoice", "Funder", "Issued", "Amount", "Reason"],
        lambda row: [
            row.invoice_reference,
            row.funder_reference,
            row.issued_on.isoformat(),
            money(row.amount_cents),
            row.reason,
        ],
    )
    return (
        f"{body}\n  {report.notes} credit notes worth {money(report.amount_cents)} were issued "
        "against invoices that were withdrawn"
    )


def credit_on_void_invoice_csv(report: CreditOnVoid) -> str:
    """The same rows as a file."""
    return csv_text(
        ["credit_id", "invoice_reference", "funder_reference", "issued_on", "amount", "reason"],
        [
            [
                row.credit_id,
                row.invoice_reference,
                row.funder_reference,
                row.issued_on.isoformat(),
                f"{row.amount_cents / 100:.2f}",
                row.reason,
            ]
            for row in report.rows
        ],
    )
