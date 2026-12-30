"""What the invoices charged in tax, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money, percent
from rotessa.cli.render.collection import csv_text
from rotessa.domain.invoice_tax import InvoiceTax


def invoice_tax_text(report: InvoiceTax) -> str:
    """Each month's subtotal, tax and the rate the tax came to."""
    body = listing(
        report.months,
        "No invoices were issued in the window.",
        ["Month", "Invoices", "Subtotal", "Tax", "Rate"],
        lambda month: [
            month.month_start.isoformat()[:7],
            str(month.invoices),
            money(month.subtotal_cents),
            money(month.tax_cents),
            "-" if month.tax_bp is None else percent(month.tax_bp),
        ],
    )
    across = report.tax_bp
    return (
        f"{body}\n  {money(report.tax_cents)} of tax across the window, "
        f"{'-' if across is None else percent(across)} of what was billed"
    )


def invoice_tax_csv(report: InvoiceTax) -> str:
    """The same rows as a file, one month each."""
    return csv_text(
        ["month", "invoices", "subtotal_cents", "tax_cents", "total_cents", "tax_bp"],
        [
            [
                month.month_start.isoformat()[:7],
                str(month.invoices),
                str(month.subtotal_cents),
                str(month.tax_cents),
                str(month.total_cents),
                "" if month.tax_bp is None else str(month.tax_bp),
            ]
            for month in report.months
        ],
    )
