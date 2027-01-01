"""What each client's plan is worth a week, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import money, signed_hours
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.client_plan_value import PlanValueBook


def client_plan_value_table(report: PlanValueBook) -> ReportTable:
    """Each client's week, the rate behind it and what it is worth."""
    return ReportTable(
        fields=[
            "client_reference",
            "client_name",
            "funder_reference",
            "weekly_minutes",
            "hourly_rate_cents",
            "weekly_value_cents",
        ],
        rows=[
            (
                row.client_reference,
                row.client_name,
                row.funder_reference,
                row.weekly_minutes,
                row.hourly_rate_cents,
                row.weekly_value_cents,
            )
            for row in report.rows
        ],
        headings=["Client", "Contract", "A week", "Rate", "Worth"],
        empty="No client has a plan asking for care.",
        total=(
            f"{signed_hours(report.weekly_minutes)} hours a week across the plans, "
            f"{money(report.weekly_value_cents)} a week of agreed care"
        ),
        display_rows=[
            [
                f"{row.client_name} ({row.client_reference})",
                row.funder_reference,
                signed_hours(row.weekly_minutes),
                money(row.hourly_rate_cents),
                money(row.weekly_value_cents),
            ]
            for row in report.rows
        ],
    )
