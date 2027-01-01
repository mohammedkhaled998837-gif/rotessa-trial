"""Payments received against a draft invoice."""

from __future__ import annotations

from rotessa.cli.render.base import money
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.payment_on_draft_invoice import PaymentOnDraftReport


def payment_on_draft_invoice_table(report: PaymentOnDraftReport) -> ReportTable:
    """By the day the money came in."""
    return ReportTable(
        fields=["payment_id", "number", "funder_reference", "amount_cents", "received_on"],
        rows=[
            (
                row.payment_id,
                row.number,
                row.funder_reference,
                row.amount_cents,
                row.received_on.isoformat(),
            )
            for row in report.rows
        ],
        headings=["Received", "Invoice", "Funder", "Amount"],
        empty="No money is received against a draft invoice.",
        total=(
            f"{report.payments} payments worth {money(report.amount_cents)} across "
            f"{report.funders} funders were received against a draft"
        ),
        display_rows=[
            [
                row.received_on.isoformat(),
                row.number,
                row.funder_reference,
                money(row.amount_cents),
            ]
            for row in report.rows
        ],
    )
