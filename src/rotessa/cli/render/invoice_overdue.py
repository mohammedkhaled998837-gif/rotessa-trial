"""Overdue invoices, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.invoice_overdue import InvoiceOverdue


def invoice_overdue_text(report: InvoiceOverdue) -> str:
    """Every overdue invoice, the longest late first."""
    body = listing(
        report.rows,
        "No invoice is past its due day as of that day.",
        ["Invoice", "Funder", "Was due", "Owed", "Late"],
        lambda row: [
            row.number,
            row.funder_reference,
            row.due_on.isoformat(),
            money(row.due_cents),
            f"{row.days_late}d",
        ],
    )
    return (
        f"{body}\n  {money(report.due_cents)} owed on {report.invoices} invoices across "
        f"{report.funders} funders as of {report.as_of.isoformat()}, the worst "
        f"{report.worst_days_late} days late"
    )


def invoice_overdue_csv(report: InvoiceOverdue) -> str:
    """The same rows as a file."""
    return csv_text(
        ["number", "funder_reference", "due_on", "due_cents", "days_late"],
        [
            [
                row.number,
                row.funder_reference,
                row.due_on.isoformat(),
                str(row.due_cents),
                str(row.days_late),
            ]
            for row in report.rows
        ],
    )
