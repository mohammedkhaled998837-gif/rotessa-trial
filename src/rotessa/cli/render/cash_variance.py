"""What arrived against what was still owed, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import money
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.cash_variance import CashVariance


def cash_variance_table(report: CashVariance) -> ReportTable:
    """Each month's still-owed money, the money that arrived and the gap."""
    return ReportTable(
        fields=["month", "still_due_cents", "received_cents", "gap_cents", "gap_bp"],
        rows=[
            (
                month.month_start.isoformat()[:7],
                month.still_due_cents,
                month.received_cents,
                month.gap_cents,
                month.gap_bp,
            )
            for month in report.months
        ],
        headings=["Month", "Still due", "Received", "Gap"],
        empty="No months in the window.",
        total=(
            f"{money(report.received_cents)} received against "
            f"{money(report.still_due_cents)} still owed"
        ),
        display_rows=[
            [
                month.month_start.isoformat()[:7],
                money(month.still_due_cents),
                money(month.received_cents),
                money(month.gap_cents),
            ]
            for month in report.months
        ],
    )
