"""Disputes opened on a void invoice."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.dispute_on_void_invoice import DisputeOnVoidInvoiceReport


def dispute_on_void_invoice_text(report: DisputeOnVoidInvoiceReport) -> str:
    """By the day the query was opened."""
    body = listing(
        report.rows,
        "No query is held against a void invoice.",
        ["Opened", "Invoice", "Funder", "Amount", "Reason"],
        lambda row: [
            row.opened_on.isoformat(),
            row.number,
            row.funder_reference,
            money(row.amount_cents),
            row.reason,
        ],
    )
    return (
        f"{body}\n  {report.disputes} queries worth {money(report.amount_cents)} are held against "
        "an invoice that was voided"
    )


def dispute_on_void_invoice_csv(report: DisputeOnVoidInvoiceReport) -> str:
    """The same rows as a file."""
    return csv_text(
        ["dispute_id", "number", "funder_reference", "amount_cents", "opened_on", "reason"],
        [
            [
                row.dispute_id,
                row.number,
                row.funder_reference,
                str(row.amount_cents),
                row.opened_on.isoformat(),
                row.reason,
            ]
            for row in report.rows
        ],
    )
