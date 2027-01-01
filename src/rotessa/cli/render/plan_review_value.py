"""What the care behind an overdue review is worth, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import money, signed_hours
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.plan_review_value import PlanReviewValue


def plan_review_value_table(report: PlanReviewValue) -> ReportTable:
    """Each overdue review, how late it is and what its week is worth."""
    return ReportTable(
        fields=[
            "client_reference",
            "client_name",
            "version",
            "review_due_on",
            "days_late",
            "weekly_minutes",
            "weekly_value_cents",
        ],
        rows=[
            (
                row.client_reference,
                row.client_name,
                row.version,
                row.review_due_on.isoformat(),
                row.days_late,
                row.weekly_minutes,
                row.weekly_value_cents,
            )
            for row in report.rows
        ],
        headings=["Client", "Version", "Due", "Late", "A week", "Worth"],
        empty="Every plan review is up to date.",
        total=(
            f"{len(report.rows)} reviews overdue on "
            f"{signed_hours(report.weekly_minutes)} hours a week, "
            f"{money(report.weekly_value_cents)} a week of care nobody has reviewed"
        ),
        display_rows=[
            [
                f"{row.client_name} ({row.client_reference})",
                str(row.version),
                row.review_due_on.isoformat(),
                f"{row.days_late} days",
                signed_hours(row.weekly_minutes),
                money(row.weekly_value_cents),
            ]
            for row in report.rows
        ],
    )
