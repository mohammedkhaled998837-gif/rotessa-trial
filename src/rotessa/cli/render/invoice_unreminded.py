"""Invoices that fell due unchased, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import money
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.invoice_unreminded import InvoiceUnreminded


def invoice_unreminded_table(report: InvoiceUnreminded) -> ReportTable:
    """The oldest due date first."""
    return ReportTable(
        fields=["number", "funder_reference", "due_on", "days_late", "due_cents"],
        rows=[
            (
                row.number,
                row.funder_reference,
                row.due_on.isoformat(),
                row.days_late,
                row.due_cents,
            )
            for row in report.rows
        ],
        headings=["Invoice", "Funder", "Due", "Days late", "Due now"],
        empty="Every invoice that fell due was chased.",
        total=(
            f"{report.invoices} invoices were never chased, {money(report.due_cents)} still due"
        ),
        display_rows=[
            [
                row.number,
                row.funder_reference,
                row.due_on.isoformat(),
                str(row.days_late),
                money(row.due_cents),
            ]
            for row in report.rows
        ],
    )
