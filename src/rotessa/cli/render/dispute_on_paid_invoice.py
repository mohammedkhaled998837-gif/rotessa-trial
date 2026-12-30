"""Disputes on paid invoices, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.dispute_on_paid_invoice import DisputeOnPaid


def dispute_on_paid_invoice_text(report: DisputeOnPaid) -> str:
    """The earliest first."""
    body = listing(
        report.rows,
        "No dispute stands against an invoice that is paid.",
        ["Invoice", "Funder", "Opened", "Amount", "Reason"],
        lambda row: [
            row.invoice_reference,
            row.funder_reference,
            row.opened_on.isoformat(),
            money(row.amount_cents),
            row.reason,
        ],
    )
    return (
        f"{body}\n  {report.disputes} disputes worth {money(report.amount_cents)} were opened on "
        "invoices that were already paid"
    )


def dispute_on_paid_invoice_csv(report: DisputeOnPaid) -> str:
    """The same rows as a file."""
    return csv_text(
        ["dispute_id", "invoice_reference", "funder_reference", "opened_on", "amount", "reason"],
        [
            [
                row.dispute_id,
                row.invoice_reference,
                row.funder_reference,
                row.opened_on.isoformat(),
                f"{row.amount_cents / 100:.2f}",
                row.reason,
            ]
            for row in report.rows
        ],
    )
