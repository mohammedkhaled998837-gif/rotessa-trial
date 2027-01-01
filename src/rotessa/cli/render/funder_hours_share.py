"""How much of the delivered care each contract carries, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import signed_hours
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.funder_hours_share import FunderHoursShare


def funder_hours_share_table(report: FunderHoursShare) -> ReportTable:
    """Each funder's visits, delivered hours and share of the rota."""
    return ReportTable(
        fields=["funder", "visits", "minutes", "share_bp"],
        rows=[
            (
                row.funder_reference,
                row.visits,
                row.minutes,
                report.share_bp(row),
            )
            for row in report.funders
        ],
        headings=["Funder", "Visits", "Hours", "Share"],
        empty="No delivered care in the window.",
        total=(f"{report.visits} visits, {report.minutes // 60}h delivered"),
        display_rows=[
            [
                row.funder_reference,
                str(row.visits),
                signed_hours(row.minutes),
                f"{report.share_bp(row) / 100:.1f}%",
            ]
            for row in report.funders
        ],
    )
