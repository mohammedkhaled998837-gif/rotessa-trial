"""Invoices issued early, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.invoice_issued_early import InvoiceIssuedEarlyReport


def invoice_issued_early_text(report: InvoiceIssuedEarlyReport) -> str:
    """The earliest first."""
    body = listing(
        report.rows,
        "Every invoice went out after its period closed.",
        ["Invoice", "Funder", "Issued", "Period ends", "Days early", "Claimed"],
        lambda row: [
            row.invoice_reference,
            row.funder_reference,
            row.issued_on.isoformat(),
            row.period_end.isoformat(),
            str(row.days_early),
            money(row.amount_cents),
        ],
    )
    return (
        f"{body}\n  {report.invoices} invoices worth {money(report.amount_cents)} across "
        f"{report.funders} funders went out before their period closed"
    )


def invoice_issued_early_csv(report: InvoiceIssuedEarlyReport) -> str:
    """The same rows as a file."""
    return csv_text(
        [
            "invoice_reference",
            "funder_reference",
            "issued_on",
            "period_end",
            "days_early",
            "claimed",
        ],
        [
            [
                row.invoice_reference,
                row.funder_reference,
                row.issued_on.isoformat(),
                row.period_end.isoformat(),
                str(row.days_early),
                f"{row.amount_cents / 100:.2f}",
            ]
            for row in report.rows
        ],
    )
