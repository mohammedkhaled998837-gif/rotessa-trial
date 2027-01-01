"""What each contract made, month by month, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import money
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.funder_margin_trend import FunderMarginTrend


def funder_margin_trend_table(report: FunderMarginTrend) -> ReportTable:
    """Each contract's months, the contract's own months read together."""
    return ReportTable(
        fields=["funder_reference", "month", "billed_cents", "pay_cents", "margin_cents"],
        rows=[
            (
                row.funder_reference,
                row.month_start.isoformat()[:7],
                row.billed_cents,
                row.pay_cents,
                row.margin_cents,
            )
            for row in report.rows
        ],
        headings=["Contract", "Month", "Billed", "Pay", "Left"],
        empty="No contract had money in the window.",
        total=(f"{money(report.margin_cents)} left across {report.funders} contracts"),
        display_rows=[
            [
                row.funder_reference,
                row.month_start.isoformat()[:7],
                money(row.billed_cents),
                money(row.pay_cents),
                money(row.margin_cents),
            ]
            for row in report.rows
        ],
    )
