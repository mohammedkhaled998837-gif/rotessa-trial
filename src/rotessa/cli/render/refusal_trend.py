"""How often medicine was refused, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import percent
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.refusal_trend import RefusalTrend


def refusal_trend_table(report: RefusalTrend) -> ReportTable:
    """Each month's doses and the ones refused."""
    return ReportTable(
        fields=["month", "doses", "refused", "withheld", "refused_bp"],
        rows=[
            (
                row.month_start.isoformat()[:7],
                row.doses,
                row.refused,
                row.withheld,
                row.refused_bp,
            )
            for row in report.rows
        ],
        headings=["Month", "Doses", "Refused", "Withheld", "Share"],
        empty="No dose was recorded in the window.",
        total=(
            f"{report.refused} refusals out of {report.doses} doses, "
            f"{percent(report.refused_bp)} across the window"
        ),
        display_rows=[
            [
                row.month_start.isoformat()[:7],
                str(row.doses),
                str(row.refused),
                str(row.withheld),
                percent(row.refused_bp),
            ]
            for row in report.rows
        ],
    )
