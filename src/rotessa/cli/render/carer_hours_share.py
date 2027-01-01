"""How much of the delivered care each carer did, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import signed_hours
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.carer_hours_share import CarerHoursShare


def carer_hours_share_table(report: CarerHoursShare) -> ReportTable:
    """Each carer's visits, delivered hours and share of the rota."""
    return ReportTable(
        fields=["carer", "name", "visits", "minutes", "share_bp"],
        rows=[
            (
                row.carer_reference,
                row.carer_name,
                row.visits,
                row.minutes,
                report.share_bp(row),
            )
            for row in report.carers
        ],
        headings=["Carer", "Name", "Visits", "Hours", "Share"],
        empty="No delivered care in the window.",
        total=(
            f"{report.visits} visits, {report.minutes // 60}h {report.minutes % 60:02d}m delivered"
        ),
        display_rows=[
            [
                row.carer_reference,
                row.carer_name,
                str(row.visits),
                signed_hours(row.minutes),
                f"{report.share_bp(row) / 100:.1f}%",
            ]
            for row in report.carers
        ],
    )
