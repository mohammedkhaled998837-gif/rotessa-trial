"""Invoice lines that bill nothing, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import money
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.invoice_zero_lines import InvoiceZeroLines


def invoice_zero_lines_table(report: InvoiceZeroLines) -> ReportTable:
    """By invoice number."""
    return ReportTable(
        fields=["number", "funder_reference", "client_reference", "minutes", "amount_cents"],
        rows=[
            (
                row.number,
                row.funder_reference,
                row.client_reference,
                row.minutes,
                row.amount_cents,
            )
            for row in report.rows
        ],
        headings=["Invoice", "Funder", "Client", "Minutes", "Money"],
        empty="Every funded line has a charge.",
        total=(f"{report.lines} funded invoice lines bill nothing"),
        display_rows=[
            [
                row.number,
                row.funder_reference,
                row.client_reference,
                str(row.minutes),
                money(row.amount_cents),
            ]
            for row in report.rows
        ],
    )
