"""What was given up on, month by month, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import money
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.write_off_trend import WriteOffTrend


def write_off_trend_table(report: WriteOffTrend) -> ReportTable:
    """Each month's write-offs, one line each."""
    return ReportTable(
        fields=["month", "balances", "amount_cents"],
        rows=[
            (
                row.month_start.isoformat()[:7],
                row.balances,
                row.amount_cents,
            )
            for row in report.rows
        ],
        headings=["Month", "Balances", "Given up"],
        empty="Nothing was written off in the window.",
        total=(f"{money(report.amount_cents)} given up across {report.balances} balances"),
        display_rows=[
            [
                row.month_start.isoformat()[:7],
                str(row.balances),
                money(row.amount_cents),
            ]
            for row in report.rows
        ],
    )
