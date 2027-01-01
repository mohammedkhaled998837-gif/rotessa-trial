"""Active plans with no lines, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.plan_no_lines import PlanNoLines


def plan_no_lines_table(report: PlanNoLines) -> ReportTable:
    """The oldest plan first."""
    return ReportTable(
        fields=["plan_id", "client_reference", "client_name", "starts_on", "version"],
        rows=[
            (
                row.plan_id,
                row.client_reference,
                row.client_name,
                row.starts_on.isoformat(),
                row.version,
            )
            for row in report.rows
        ],
        headings=["Client", "Name", "Version", "Started"],
        empty="Every active plan generates visits.",
        total=(f"{report.plans} active plans carry no lines"),
        display_rows=[
            [
                row.client_reference,
                row.client_name,
                str(row.version),
                row.starts_on.isoformat(),
            ]
            for row in report.rows
        ],
    )
