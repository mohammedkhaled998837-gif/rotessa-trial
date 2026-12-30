"""How long each contract's period waits to be billed, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.billing_lag import BillingLag


def billing_lag_text(report: BillingLag) -> str:
    """Each contract's invoices, the middle wait and the longest."""
    body = listing(
        report.rows,
        "No invoices were issued in the window.",
        ["Contract", "Invoices", "Median", "Worst", "Billed"],
        lambda row: [
            row.funder_reference,
            str(row.invoices),
            f"{row.median_days} days" if row.median_days is not None else "",
            f"{row.worst_days} days" if row.worst_days is not None else "",
            money(row.billed_cents),
        ],
    )
    across = report.median_days
    return (
        f"{body}\n  {report.invoices} invoices, "
        f"{'-' if across is None else f'{across} days'} in the middle across the window"
    )


def billing_lag_csv(report: BillingLag) -> str:
    """The same rows as a file, one contract each."""
    return csv_text(
        ["funder_reference", "invoices", "median_days", "worst_days", "billed_cents"],
        [
            [
                row.funder_reference,
                str(row.invoices),
                str(row.median_days) if row.median_days is not None else "",
                str(row.worst_days) if row.worst_days is not None else "",
                str(row.billed_cents),
            ]
            for row in report.rows
        ],
    )
