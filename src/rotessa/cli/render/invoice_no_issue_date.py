"""Invoices with no issue date, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import money
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.invoice_no_issue_date import InvoiceNoIssueDate


def invoice_no_issue_date_table(report: InvoiceNoIssueDate) -> ReportTable:
    """The largest still owed first."""
    return ReportTable(
        fields=["number", "funder_reference", "state", "total_cents", "outstanding_cents"],
        rows=[
            (
                row.number,
                row.funder_reference,
                row.state,
                row.total_cents,
                row.outstanding_cents,
            )
            for row in report.rows
        ],
        headings=["Invoice", "Funder", "State", "Total", "Still owed"],
        empty="Every invoice on the books says when it went out.",
        total=(
            f"{report.invoices} invoices carry no issue date, "
            f"{money(report.outstanding_cents)} owed on them"
        ),
        display_rows=[
            [
                row.number,
                row.funder_reference,
                row.state,
                money(row.total_cents),
                money(row.outstanding_cents),
            ]
            for row in report.rows
        ],
    )
