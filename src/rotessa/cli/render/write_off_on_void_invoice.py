"""Write-offs booked against a void invoice."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.write_off_on_void_invoice import WriteOffOnVoidInvoiceReport


def write_off_on_void_invoice_text(report: WriteOffOnVoidInvoiceReport) -> str:
    """By the day the loss was booked."""
    body = listing(
        report.rows,
        "Nothing is written off against a void invoice.",
        ["Written off", "Invoice", "Funder", "Amount", "Reason"],
        lambda row: [
            row.written_off_on.isoformat(),
            row.number,
            row.funder_reference,
            money(row.amount_cents),
            row.reason,
        ],
    )
    return (
        f"{body}\n  {report.write_offs} write-offs worth {money(report.amount_cents)} were booked "
        "against an invoice that was voided"
    )


def write_off_on_void_invoice_csv(report: WriteOffOnVoidInvoiceReport) -> str:
    """The same rows as a file."""
    return csv_text(
        ["write_off_id", "number", "funder_reference", "amount_cents", "written_off_on", "reason"],
        [
            [
                row.write_off_id,
                row.number,
                row.funder_reference,
                str(row.amount_cents),
                row.written_off_on.isoformat(),
                row.reason,
            ]
            for row in report.rows
        ],
    )
