"""Overlapping pay periods, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.pay_line_period_overlap import PayLinePeriodOverlap


def pay_line_period_overlap_text(report: PayLinePeriodOverlap) -> str:
    """By carer."""
    body = listing(
        report.rows,
        "No two live pay lines for one carer pay the same days.",
        ["Carer", "First", "Second", "Paid"],
        lambda row: [
            row.carer_reference,
            f"{row.first_start.isoformat()} to {row.first_end.isoformat()}",
            f"{row.second_start.isoformat()} to {row.second_end.isoformat()}",
            money(row.paid_cents),
        ],
    )
    return (
        f"{body}\n  {report.pairs} pairs of pay lines across {report.carers} carers pay "
        f"overlapping days, {money(report.paid_cents)} paid between them"
    )


def pay_line_period_overlap_csv(report: PayLinePeriodOverlap) -> str:
    """The same rows as a file."""
    return csv_text(
        ["carer_reference", "first_start", "first_end", "second_start", "second_end", "paid"],
        [
            [
                row.carer_reference,
                row.first_start.isoformat(),
                row.first_end.isoformat(),
                row.second_start.isoformat(),
                row.second_end.isoformat(),
                f"{row.paid_cents / 100:.2f}",
            ]
            for row in report.rows
        ],
    )
