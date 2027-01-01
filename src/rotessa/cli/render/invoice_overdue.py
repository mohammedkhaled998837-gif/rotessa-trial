"""Overdue invoices, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import money
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.invoice_overdue import InvoiceOverdue


def invoice_overdue_table(report: InvoiceOverdue) -> ReportTable:
    """Every overdue invoice, the longest late first."""
    return ReportTable(
        fields=["number", "funder_reference", "due_on", "due_cents", "days_late"],
        rows=[
            (
                row.number,
                row.funder_reference,
                row.due_on.isoformat(),
                row.due_cents,
                row.days_late,
            )
            for row in report.rows
        ],
        headings=["Invoice", "Funder", "Was due", "Owed", "Late"],
        empty="No invoice is past its due day as of that day.",
        total=(
            f"{money(report.due_cents)} owed on {report.invoices} invoices across "
            f"{report.funders} funders as of {report.as_of.isoformat()}, the worst "
            f"{report.worst_days_late} days late"
        ),
        display_rows=[
            [
                row.number,
                row.funder_reference,
                row.due_on.isoformat(),
                money(row.due_cents),
                f"{row.days_late}d",
            ]
            for row in report.rows
        ],
    )
