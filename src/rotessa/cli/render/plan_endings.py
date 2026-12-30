"""Care that ends in the window, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.plan_endings import PlanEndings


def _hours(minutes: int) -> str:
    """Minutes as hours and minutes, the way a rota is read."""
    return f"{minutes // 60}.{minutes % 60:02d}"


def plan_endings_text(report: PlanEndings) -> str:
    """Each plan that ends, the day it ends and what its week was worth."""
    body = listing(
        report.rows,
        "No plan ends in the window.",
        ["Client", "Version", "Ends", "A week", "Value"],
        lambda row: [
            f"{row.client_name} ({row.client_reference})",
            str(row.version),
            row.ends_on.isoformat(),
            _hours(row.weekly_minutes),
            money(row.weekly_value_cents),
        ],
    )
    return (
        f"{body}\n  {len(report.rows)} plans ending across {report.clients} clients take "
        f"{_hours(report.weekly_minutes)} hours a week and "
        f"{money(report.weekly_value_cents)} a week of billing with them"
    )


def plan_endings_csv(report: PlanEndings) -> str:
    """The same rows as a file, one plan each."""
    return csv_text(
        [
            "client_reference",
            "client_name",
            "version",
            "ends_on",
            "weekly_minutes",
            "weekly_value_cents",
        ],
        [
            [
                row.client_reference,
                row.client_name,
                str(row.version),
                row.ends_on.isoformat(),
                str(row.weekly_minutes),
                str(row.weekly_value_cents),
            ]
            for row in report.rows
        ],
    )
