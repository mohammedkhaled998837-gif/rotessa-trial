"""Disputes opened on a void invoice."""

from __future__ import annotations

from rotessa.cli.render.base import money
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.dispute_on_void_invoice import DisputeOnVoidInvoiceReport


def dispute_on_void_invoice_table(report: DisputeOnVoidInvoiceReport) -> ReportTable:
    """By the day the query was opened."""
    return ReportTable(
        fields=["dispute_id", "number", "funder_reference", "amount_cents", "opened_on", "reason"],
        rows=[
            (
                row.dispute_id,
                row.number,
                row.funder_reference,
                row.amount_cents,
                row.opened_on.isoformat(),
                row.reason,
            )
            for row in report.rows
        ],
        headings=["Opened", "Invoice", "Funder", "Amount", "Reason"],
        empty="No query is held against a void invoice.",
        total=(
            f"{report.disputes} queries worth {money(report.amount_cents)} are held against "
            "an invoice that was voided"
        ),
        display_rows=[
            [
                row.opened_on.isoformat(),
                row.number,
                row.funder_reference,
                money(row.amount_cents),
                row.reason,
            ]
            for row in report.rows
        ],
    )
