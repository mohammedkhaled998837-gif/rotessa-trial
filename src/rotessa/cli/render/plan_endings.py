"""Care that ends in the window, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import money, signed_hours
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.plan_endings import PlanEndings


def plan_endings_table(report: PlanEndings) -> ReportTable:
    """Each plan that ends, the day it ends and what its week was worth."""
    return ReportTable(
        fields=[
            "client_reference",
            "client_name",
            "version",
            "ends_on",
            "weekly_minutes",
            "weekly_value_cents",
        ],
        rows=[
            (
                row.client_reference,
                row.client_name,
                row.version,
                row.ends_on.isoformat(),
                row.weekly_minutes,
                row.weekly_value_cents,
            )
            for row in report.rows
        ],
        headings=["Client", "Version", "Ends", "A week", "Value"],
        empty="No plan ends in the window.",
        total=(
            f"{len(report.rows)} plans ending across {report.clients} clients take "
            f"{signed_hours(report.weekly_minutes)} hours a week and "
            f"{money(report.weekly_value_cents)} a week of billing with them"
        ),
        display_rows=[
            [
                f"{row.client_name} ({row.client_reference})",
                str(row.version),
                row.ends_on.isoformat(),
                signed_hours(row.weekly_minutes),
                money(row.weekly_value_cents),
            ]
            for row in report.rows
        ],
    )
