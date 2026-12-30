"""Invoice lines whose money is not their minutes at their rate."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.invoice_line_amount_mismatch import LineAmountMismatchReport


def invoice_line_amount_mismatch_text(report: LineAmountMismatchReport) -> str:
    """By invoice."""
    body = listing(
        report.rows,
        "Every invoice line is its minutes at its own rate.",
        ["Invoice", "Funder", "Client", "Minutes", "Rate", "Amount", "Rate gives", "Difference"],
        lambda row: [
            row.number,
            row.funder_reference,
            row.client_reference,
            str(row.minutes),
            money(row.rate_cents),
            money(row.amount_cents),
            money(row.expected_cents),
            money(row.difference_cents),
        ],
    )
    return (
        f"{body}\n  {report.lines} invoice lines do not match their minutes at the rate: "
        f"{money(report.over_cents)} over, {money(report.short_cents)} short"
    )


def invoice_line_amount_mismatch_csv(report: LineAmountMismatchReport) -> str:
    """The same rows as a file."""
    return csv_text(
        [
            "line_id",
            "number",
            "funder_reference",
            "client_reference",
            "minutes",
            "rate_cents",
            "amount_cents",
            "expected_cents",
        ],
        [
            [
                row.line_id,
                row.number,
                row.funder_reference,
                row.client_reference,
                str(row.minutes),
                str(row.rate_cents),
                str(row.amount_cents),
                str(row.expected_cents),
            ]
            for row in report.rows
        ],
    )
