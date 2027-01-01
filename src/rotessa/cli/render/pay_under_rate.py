"""Pay lines paid short, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import money, signed_hours
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.pay_under_rate import PayUnderRate


def pay_under_rate_table(report: PayUnderRate) -> ReportTable:
    """Every short line, the largest gap first."""
    return ReportTable(
        fields=[
            "carer_reference",
            "period_start",
            "period_end",
            "minutes",
            "paid_cents",
            "expected_cents",
            "short_cents",
        ],
        rows=[
            (
                row.carer_reference,
                row.period_start.isoformat(),
                row.period_end.isoformat(),
                row.minutes,
                row.paid_cents,
                row.expected_cents,
                row.short_cents,
            )
            for row in report.rows
        ],
        headings=["Carer", "Period ends", "Hours", "Paid", "At the rate", "Short"],
        empty="No pay line paid less than the carer's rate.",
        total=(
            f"{report.lines} lines paid short for {report.carers} carers, "
            f"{money(report.short_cents)} missing"
        ),
        display_rows=[
            [
                row.carer_reference,
                row.period_end.isoformat(),
                signed_hours(row.minutes),
                money(row.paid_cents),
                money(row.expected_cents),
                money(row.short_cents),
            ]
            for row in report.rows
        ],
    )
