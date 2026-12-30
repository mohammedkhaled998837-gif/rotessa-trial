"""Pay lines that do not match their minutes at the carer's rate."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.pay_line_rate_mismatch import PayLineRateMismatch


def pay_line_rate_mismatch_text(report: PayLineRateMismatch) -> str:
    """By carer."""
    body = listing(
        report.rows,
        "Every pay line is its minutes at the carer's rate.",
        ["Carer", "Period ends", "Minutes", "Paid", "Rate gives", "Difference"],
        lambda row: [
            row.carer_reference,
            row.period_end.isoformat(),
            str(row.minutes),
            money(row.amount_cents),
            money(row.expected_cents),
            money(row.difference_cents),
        ],
    )
    return (
        f"{body}\n  {report.lines} pay lines across {report.carers} carers do not match their "
        f"minutes at the rate: {money(report.overpaid_cents)} overpaid, "
        f"{money(report.short_cents)} short"
    )


def pay_line_rate_mismatch_csv(report: PayLineRateMismatch) -> str:
    """The same rows as a file."""
    return csv_text(
        [
            "pay_line_id",
            "carer_reference",
            "period_end",
            "minutes",
            "amount_cents",
            "expected_cents",
        ],
        [
            [
                row.pay_line_id,
                row.carer_reference,
                row.period_end.isoformat(),
                str(row.minutes),
                str(row.amount_cents),
                str(row.expected_cents),
            ]
            for row in report.rows
        ],
    )
