"""What each carer is owed, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import money, signed_hours
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.pay_owed import PayOwed


def pay_owed_table(report: PayOwed) -> ReportTable:
    """Each carer's unpaid pay, the most owed first."""
    return ReportTable(
        fields=[
            "carer_reference",
            "periods",
            "minutes",
            "owed_cents",
            "oldest_period_end",
            "waiting_days",
        ],
        rows=[
            (
                row.carer_reference,
                row.periods,
                row.minutes,
                row.owed_cents,
                row.oldest_period_end.isoformat(),
                row.waiting_days,
            )
            for row in report.rows
        ],
        headings=["Carer", "Periods", "Hours", "Owed", "Oldest period", "Waiting"],
        empty="No carer is owed anything as of that day.",
        total=(
            f"{money(report.owed_cents)} owed to {report.carers} carers as of "
            f"{report.as_of.isoformat()}, the longest wait {report.longest_wait} days"
        ),
        display_rows=[
            [
                row.carer_reference,
                str(row.periods),
                signed_hours(row.minutes),
                money(row.owed_cents),
                row.oldest_period_end.isoformat(),
                f"{row.waiting_days}d",
            ]
            for row in report.rows
        ],
    )
