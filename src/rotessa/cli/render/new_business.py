"""What care the agency won, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import money, signed_hours
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.new_business import NewBusiness


def new_business_table(report: NewBusiness) -> ReportTable:
    """Each client won, the week it was won with and what it is worth."""
    return ReportTable(
        fields=[
            "client_reference",
            "client_name",
            "funder_reference",
            "starts_on",
            "weekly_minutes",
            "weekly_value_cents",
        ],
        rows=[
            (
                row.client_reference,
                row.client_name,
                row.funder_reference,
                row.starts_on.isoformat(),
                row.weekly_minutes,
                row.weekly_value_cents,
            )
            for row in report.rows
        ],
        headings=["Client", "Contract", "Started", "A week", "Worth"],
        empty="No client started with the agency in the window.",
        total=(
            f"{report.clients} clients won for "
            f"{signed_hours(report.weekly_minutes)} hours a week "
            f"and {money(report.weekly_value_cents)} a week, beside "
            f"{report.rewrites} rewritten plans"
        ),
        display_rows=[
            [
                f"{row.client_name} ({row.client_reference})",
                row.funder_reference,
                row.starts_on.isoformat(),
                signed_hours(row.weekly_minutes),
                money(row.weekly_value_cents),
            ]
            for row in report.rows
        ],
    )
