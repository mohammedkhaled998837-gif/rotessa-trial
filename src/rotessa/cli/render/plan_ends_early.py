"""Care plans that end before they start, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.plan_ends_early import PlanEndsEarlyReport


def plan_ends_early_table(report: PlanEndsEarlyReport) -> ReportTable:
    """By the day the plan starts."""
    return ReportTable(
        fields=["plan_id", "client_reference", "version", "starts_on", "ends_on", "days_short"],
        rows=[
            (
                row.plan_id,
                row.client_reference,
                row.version,
                row.starts_on.isoformat(),
                row.ends_on.isoformat(),
                row.days_short,
            )
            for row in report.rows
        ],
        headings=["Starts", "Ends", "Client", "Version", "Days short"],
        empty="Every plan ends on or after the day it starts.",
        total=(f"{report.plans} plans across {report.clients} clients end before they start"),
        display_rows=[
            [
                row.starts_on.isoformat(),
                row.ends_on.isoformat(),
                row.client_reference,
                str(row.version),
                str(row.days_short),
            ]
            for row in report.rows
        ],
    )
