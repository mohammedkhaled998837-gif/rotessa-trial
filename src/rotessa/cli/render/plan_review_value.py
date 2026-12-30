"""What the care behind an overdue review is worth, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.plan_review_value import PlanReviewValue


def _hours(minutes: int) -> str:
    """Minutes as hours and minutes, the way a rota is read."""
    return f"{minutes // 60}.{minutes % 60:02d}"


def plan_review_value_text(report: PlanReviewValue) -> str:
    """Each overdue review, how late it is and what its week is worth."""
    body = listing(
        report.rows,
        "Every plan review is up to date.",
        ["Client", "Version", "Due", "Late", "A week", "Worth"],
        lambda row: [
            f"{row.client_name} ({row.client_reference})",
            str(row.version),
            row.review_due_on.isoformat(),
            f"{row.days_late} days",
            _hours(row.weekly_minutes),
            money(row.weekly_value_cents),
        ],
    )
    return (
        f"{body}\n  {len(report.rows)} reviews overdue on "
        f"{_hours(report.weekly_minutes)} hours a week, "
        f"{money(report.weekly_value_cents)} a week of care nobody has reviewed"
    )


def plan_review_value_csv(report: PlanReviewValue) -> str:
    """The same rows as a file, one plan each."""
    return csv_text(
        [
            "client_reference",
            "client_name",
            "version",
            "review_due_on",
            "days_late",
            "weekly_minutes",
            "weekly_value_cents",
        ],
        [
            [
                row.client_reference,
                row.client_name,
                str(row.version),
                row.review_due_on.isoformat(),
                str(row.days_late),
                str(row.weekly_minutes),
                str(row.weekly_value_cents),
            ]
            for row in report.rows
        ],
    )
