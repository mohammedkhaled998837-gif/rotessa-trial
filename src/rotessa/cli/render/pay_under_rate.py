"""Pay lines paid short, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.pay_under_rate import PayUnderRate


def pay_under_rate_text(report: PayUnderRate) -> str:
    """Every short line, the largest gap first."""
    body = listing(
        report.rows,
        "No pay line paid less than the carer's rate.",
        ["Carer", "Period ends", "Hours", "Paid", "At the rate", "Short"],
        lambda row: [
            row.carer_reference,
            row.period_end.isoformat(),
            f"{row.minutes // 60}.{row.minutes % 60:02d}",
            money(row.paid_cents),
            money(row.expected_cents),
            money(row.short_cents),
        ],
    )
    return (
        f"{body}\n  {report.lines} lines paid short for {report.carers} carers, "
        f"{money(report.short_cents)} missing"
    )


def pay_under_rate_csv(report: PayUnderRate) -> str:
    """The same rows as a file."""
    return csv_text(
        [
            "carer_reference",
            "period_start",
            "period_end",
            "minutes",
            "paid_cents",
            "expected_cents",
            "short_cents",
        ],
        [
            [
                row.carer_reference,
                row.period_start.isoformat(),
                row.period_end.isoformat(),
                str(row.minutes),
                str(row.paid_cents),
                str(row.expected_cents),
                str(row.short_cents),
            ]
            for row in report.rows
        ],
    )
