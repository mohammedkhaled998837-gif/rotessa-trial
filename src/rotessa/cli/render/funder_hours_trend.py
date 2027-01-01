"""How much of the rota each contract carried, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import signed_hours
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.funder_hours_trend import FunderHoursTrend


def funder_hours_trend_table(report: FunderHoursTrend) -> ReportTable:
    """Each contract's months, the contract's own months read together."""
    return ReportTable(
        fields=["funder_reference", "month", "delivered_minutes"],
        rows=[
            (
                row.funder_reference,
                row.month_start.isoformat()[:7],
                row.delivered_minutes,
            )
            for row in report.rows
        ],
        headings=["Contract", "Month", "Hours"],
        empty="No care was delivered in the window.",
        total=(
            f"{signed_hours(report.delivered_minutes)} delivered across {report.funders} contracts"
        ),
        display_rows=[
            [
                row.funder_reference,
                row.month_start.isoformat()[:7],
                signed_hours(row.delivered_minutes),
            ]
            for row in report.rows
        ],
    )
