"""Overlapping invoice periods, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.invoice_period_overlap import InvoicePeriodOverlap


def invoice_period_overlap_text(report: InvoicePeriodOverlap) -> str:
    """By funder."""
    body = listing(
        report.rows,
        "No two live invoices for one funder claim the same days.",
        ["Funder", "First", "Covers", "Second", "Covers", "Claimed"],
        lambda row: [
            row.funder_reference,
            row.first_number,
            f"{row.first_start.isoformat()} to {row.first_end.isoformat()}",
            row.second_number,
            f"{row.second_start.isoformat()} to {row.second_end.isoformat()}",
            money(row.claimed_cents),
        ],
    )
    return (
        f"{body}\n  {report.pairs} pairs of invoices across {report.funders} funders claim "
        f"overlapping days, {money(report.claimed_cents)} claimed between them"
    )


def invoice_period_overlap_csv(report: InvoicePeriodOverlap) -> str:
    """The same rows as a file."""
    return csv_text(
        [
            "funder_reference",
            "first_number",
            "first_start",
            "first_end",
            "second_number",
            "second_start",
            "second_end",
            "claimed",
        ],
        [
            [
                row.funder_reference,
                row.first_number,
                row.first_start.isoformat(),
                row.first_end.isoformat(),
                row.second_number,
                row.second_start.isoformat(),
                row.second_end.isoformat(),
                f"{row.claimed_cents / 100:.2f}",
            ]
            for row in report.rows
        ],
    )
