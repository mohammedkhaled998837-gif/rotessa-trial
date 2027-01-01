"""Write-offs booked against a void invoice."""

from __future__ import annotations

from rotessa.cli.render.base import money
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.write_off_on_void_invoice import WriteOffOnVoidInvoiceReport


def write_off_on_void_invoice_table(report: WriteOffOnVoidInvoiceReport) -> ReportTable:
    """By the day the loss was booked."""
    return ReportTable(
        fields=[
            "write_off_id",
            "number",
            "funder_reference",
            "amount_cents",
            "written_off_on",
            "reason",
        ],
        rows=[
            (
                row.write_off_id,
                row.number,
                row.funder_reference,
                row.amount_cents,
                row.written_off_on.isoformat(),
                row.reason,
            )
            for row in report.rows
        ],
        headings=["Written off", "Invoice", "Funder", "Amount", "Reason"],
        empty="Nothing is written off against a void invoice.",
        total=(
            f"{report.write_offs} write-offs worth {money(report.amount_cents)} were booked "
            "against an invoice that was voided"
        ),
        display_rows=[
            [
                row.written_off_on.isoformat(),
                row.number,
                row.funder_reference,
                money(row.amount_cents),
                row.reason,
            ]
            for row in report.rows
        ],
    )
