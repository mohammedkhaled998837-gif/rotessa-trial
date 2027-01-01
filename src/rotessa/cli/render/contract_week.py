"""Contract weeks, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.contract_week import ContractWeekReport


def contract_week_table(report: ContractWeekReport) -> ReportTable:
    """Shortfall first, because that is the contract worth opening."""
    return ReportTable(
        fields=[
            "funder_reference",
            "funder_name",
            "week_start",
            "minimum_minutes",
            "delivered_minutes",
            "shortfall_minutes",
        ],
        rows=[
            (
                row.funder_reference,
                row.funder_name,
                report.week_start.isoformat(),
                row.minimum_minutes,
                row.delivered_minutes,
                row.shortfall_minutes,
            )
            for row in report.rows
        ],
        headings=["Funder", "Name", "Floor", "Delivered", "Short by"],
        empty="No contract has terms in force for that week.",
        total=(
            f"week of {report.week_start.isoformat()}: {len(report.short)} of "
            f"{len(report.rows)} contracts under their floor, "
            f"{report.shortfall_minutes} minutes short"
        ),
        display_rows=[
            [
                row.funder_reference,
                row.funder_name,
                str(row.minimum_minutes),
                str(row.delivered_minutes),
                str(row.shortfall_minutes),
            ]
            for row in report.rows
        ],
    )
