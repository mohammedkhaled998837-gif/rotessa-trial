"""Refunds sent back against a void invoice."""

from __future__ import annotations

from rotessa.cli.render.base import money
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.refund_on_void_invoice import RefundOnVoidInvoiceReport


def refund_on_void_invoice_table(report: RefundOnVoidInvoiceReport) -> ReportTable:
    """By the day the money went back."""
    return ReportTable(
        fields=["refund_id", "number", "funder_reference", "amount_cents", "refunded_on", "reason"],
        rows=[
            (
                row.refund_id,
                row.number,
                row.funder_reference,
                row.amount_cents,
                row.refunded_on.isoformat(),
                row.reason,
            )
            for row in report.rows
        ],
        headings=["Refunded", "Invoice", "Funder", "Amount", "Reason"],
        empty="No unmatched refunds on withdrawn invoices.",
        total=(
            f"{report.refunds} refunds worth {money(report.amount_cents)} went back against "
            "an invoice that was voided"
        ),
        display_rows=[
            [
                row.refunded_on.isoformat(),
                row.number,
                row.funder_reference,
                money(row.amount_cents),
                row.reason,
            ]
            for row in report.rows
        ],
    )
