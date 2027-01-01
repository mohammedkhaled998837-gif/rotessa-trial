"""Invoice lines with no description, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import money
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.invoice_line_no_description import InvoiceLineNoDescription


def invoice_line_no_description_table(report: InvoiceLineNoDescription) -> ReportTable:
    """By invoice."""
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
        empty="Every invoice line says what the care was.",
        total=(f"{report.lines} invoice lines describe nothing"),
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
