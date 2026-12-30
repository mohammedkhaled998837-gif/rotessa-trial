"""Instalments still scheduled on a void invoice."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.instalment_on_void_invoice import InstalmentOnVoidInvoiceReport


def instalment_on_void_invoice_text(report: InstalmentOnVoidInvoiceReport) -> str:
    """By the day the instalment falls due."""
    body = listing(
        report.rows,
        "No instalment is scheduled against a void invoice.",
        ["Due", "Invoice", "Funder", "Part", "Amount"],
        lambda row: [
            row.due_on.isoformat(),
            row.number,
            row.funder_reference,
            str(row.sequence),
            money(row.amount_cents),
        ],
    )
    return (
        f"{body}\n  {report.instalments} instalments worth {money(report.amount_cents)} are still "
        "scheduled on an invoice that was voided"
    )


def instalment_on_void_invoice_csv(report: InstalmentOnVoidInvoiceReport) -> str:
    """The same rows as a file."""
    return csv_text(
        ["instalment_id", "number", "funder_reference", "sequence", "amount_cents", "due_on"],
        [
            [
                row.instalment_id,
                row.number,
                row.funder_reference,
                str(row.sequence),
                str(row.amount_cents),
                row.due_on.isoformat(),
            ]
            for row in report.rows
        ],
    )
