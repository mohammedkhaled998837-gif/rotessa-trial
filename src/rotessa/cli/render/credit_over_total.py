"""Invoices credited past their total, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.credit_over_total import CreditOverTotalReport


def credit_over_total_text(report: CreditOverTotalReport) -> str:
    """By invoice."""
    body = listing(
        report.rows,
        "No invoice is credited for more than it asks for.",
        ["Invoice", "Funder", "Total", "Credited", "Excess"],
        lambda row: [
            row.number,
            row.funder_reference,
            money(row.total_cents),
            money(row.credited_cents),
            money(row.excess_cents),
        ],
    )
    return (
        f"{body}\n  {report.invoices} invoices were credited for {money(report.excess_cents)} "
        "more than they ask for"
    )


def credit_over_total_csv(report: CreditOverTotalReport) -> str:
    """The same rows as a file."""
    return csv_text(
        [
            "invoice_id",
            "number",
            "funder_reference",
            "total_cents",
            "credited_cents",
            "excess_cents",
        ],
        [
            [
                row.invoice_id,
                row.number,
                row.funder_reference,
                str(row.total_cents),
                str(row.credited_cents),
                str(row.excess_cents),
            ]
            for row in report.rows
        ],
    )
