"""What each client's plan is worth a week, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.client_plan_value import PlanValueBook


def _hours(minutes: int) -> str:
    """Minutes as hours and minutes, the way a rota is read."""
    return f"{minutes // 60}.{minutes % 60:02d}"


def client_plan_value_text(report: PlanValueBook) -> str:
    """Each client's week, the rate behind it and what it is worth."""
    body = listing(
        report.rows,
        "No client has a plan asking for care.",
        ["Client", "Contract", "A week", "Rate", "Worth"],
        lambda row: [
            f"{row.client_name} ({row.client_reference})",
            row.funder_reference,
            _hours(row.weekly_minutes),
            money(row.hourly_rate_cents),
            money(row.weekly_value_cents),
        ],
    )
    return (
        f"{body}\n  {_hours(report.weekly_minutes)} hours a week across the plans, "
        f"{money(report.weekly_value_cents)} a week of agreed care"
    )


def client_plan_value_csv(report: PlanValueBook) -> str:
    """The same rows as a file, one client each."""
    return csv_text(
        [
            "client_reference",
            "client_name",
            "funder_reference",
            "weekly_minutes",
            "hourly_rate_cents",
            "weekly_value_cents",
        ],
        [
            [
                row.client_reference,
                row.client_name,
                row.funder_reference,
                str(row.weekly_minutes),
                str(row.hourly_rate_cents),
                str(row.weekly_value_cents),
            ]
            for row in report.rows
        ],
    )
