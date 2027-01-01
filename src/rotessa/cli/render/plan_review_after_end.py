"""Plans reviewed after they end, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.plan_review_after_end import PlanReviewAfterEndReport


def plan_review_after_end_table(report: PlanReviewAfterEndReport) -> ReportTable:
    """By the day the review falls due."""
    return ReportTable(
        fields=["plan_id", "client_reference", "version", "ends_on", "review_due_on", "days_late"],
        rows=[
            (
                row.plan_id,
                row.client_reference,
                row.version,
                row.ends_on.isoformat(),
                row.review_due_on.isoformat(),
                row.days_late,
            )
            for row in report.rows
        ],
        headings=["Review due", "Plan ends", "Client", "Version", "Days late"],
        empty="Every review falls due on or before the day the plan ends.",
        total=(
            f"{report.plans} plans across {report.clients} clients are reviewed after "
            "they have already ended"
        ),
        display_rows=[
            [
                row.review_due_on.isoformat(),
                row.ends_on.isoformat(),
                row.client_reference,
                str(row.version),
                str(row.days_late),
            ]
            for row in report.rows
        ],
    )
