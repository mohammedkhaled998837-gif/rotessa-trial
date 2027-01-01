"""Invoices that took more than they ask for, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import money
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.payment_over_invoice import PaymentOverInvoiceReport


def payment_over_invoice_table(report: PaymentOverInvoiceReport) -> ReportTable:
    """By invoice."""
    return ReportTable(
        fields=[
            "invoice_id",
            "number",
            "funder_reference",
            "total_cents",
            "received_cents",
            "excess_cents",
        ],
        rows=[
            (
                row.invoice_id,
                row.number,
                row.funder_reference,
                row.total_cents,
                row.received_cents,
                row.excess_cents,
            )
            for row in report.rows
        ],
        headings=["Invoice", "Funder", "Total", "Received", "Excess"],
        empty="Every invoice takes no more than it asks for.",
        total=(
            f"{report.invoices} invoices across {report.funders} funders took "
            f"{money(report.excess_cents)} more than they ask for"
        ),
        display_rows=[
            [
                row.number,
                row.funder_reference,
                money(row.total_cents),
                money(row.received_cents),
                money(row.excess_cents),
            ]
            for row in report.rows
        ],
    )
