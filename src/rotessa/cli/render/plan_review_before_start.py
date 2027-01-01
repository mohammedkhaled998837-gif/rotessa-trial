"""Plans reviewed before they start, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.plan_review_before_start import PlanReviewBeforeStart


def plan_review_before_start_table(report: PlanReviewBeforeStart) -> ReportTable:
    """By client."""
    return ReportTable(
        fields=[
            "plan_id",
            "client_reference",
            "version",
            "starts_on",
            "review_due_on",
            "days_early",
        ],
        rows=[
            (
                row.plan_id,
                row.client_reference,
                row.version,
                row.starts_on.isoformat(),
                row.review_due_on.isoformat(),
                row.days_early,
            )
            for row in report.rows
        ],
        headings=["Client", "Plan", "Starts", "Review due", "Days early"],
        empty="Every plan comes due for review after it starts.",
        total=(
            f"{report.plans} plans for {report.clients} clients come due for review before "
            "they start"
        ),
        display_rows=[
            [
                row.client_reference,
                f"v{row.version}",
                row.starts_on.isoformat(),
                row.review_due_on.isoformat(),
                str(row.days_early),
            ]
            for row in report.rows
        ],
    )
