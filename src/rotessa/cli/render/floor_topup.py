"""Floor top-up, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.floor_topup import FloorTopupReport


def floor_topup_table(report: FloorTopupReport) -> ReportTable:
    """Worst week first, because that is the money worth chasing."""
    return ReportTable(
        fields=["funder_reference", "week_start", "shortfall_minutes", "rate_cents", "value_cents"],
        rows=[
            (
                row.funder_reference,
                row.week_start.isoformat(),
                row.shortfall_minutes,
                row.rate_cents,
                row.value_cents,
            )
            for row in report.rows
        ],
        headings=["Funder", "Week", "Short by", "Rate", "Worth"],
        empty="No week in that window came in under its floor.",
        total=(
            f"{report.weeks} weeks under the floor across {report.funders} contracts, "
            f"{report.minutes} minutes worth {report.value_cents / 100:.2f}"
        ),
        display_rows=[
            [
                row.funder_reference,
                row.week_start.isoformat(),
                f"{row.shortfall_minutes} min",
                f"{row.rate_cents / 100:.2f}",
                f"{row.value_cents / 100:.2f}",
            ]
            for row in report.rows
        ],
    )
