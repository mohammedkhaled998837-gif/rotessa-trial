"""What care the agency won, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.new_business import NewBusiness


def _hours(minutes: int) -> str:
    """Minutes as hours and minutes, the way a rota is read."""
    return f"{minutes // 60}.{minutes % 60:02d}"


def new_business_text(report: NewBusiness) -> str:
    """Each client won, the week it was won with and what it is worth."""
    body = listing(
        report.rows,
        "No client started with the agency in the window.",
        ["Client", "Contract", "Started", "A week", "Worth"],
        lambda row: [
            f"{row.client_name} ({row.client_reference})",
            row.funder_reference,
            row.starts_on.isoformat(),
            _hours(row.weekly_minutes),
            money(row.weekly_value_cents),
        ],
    )
    return (
        f"{body}\n  {report.clients} clients won for {_hours(report.weekly_minutes)} hours a week "
        f"and {money(report.weekly_value_cents)} a week, beside {report.rewrites} rewritten plans"
    )


def new_business_csv(report: NewBusiness) -> str:
    """The same rows as a file, one client each."""
    return csv_text(
        [
            "client_reference",
            "client_name",
            "funder_reference",
            "starts_on",
            "weekly_minutes",
            "weekly_value_cents",
        ],
        [
            [
                row.client_reference,
                row.client_name,
                row.funder_reference,
                row.starts_on.isoformat(),
                str(row.weekly_minutes),
                str(row.weekly_value_cents),
            ]
            for row in report.rows
        ],
    )
