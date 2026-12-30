"""Client risk reviews past due, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.risk_review_lapsed import RiskReviewLapsed


def risk_review_lapsed_text(report: RiskReviewLapsed) -> str:
    """Every review past due, the longest overdue first."""
    body = listing(
        report.rows,
        "No client risk review is past its date as of that day.",
        ["Client", "Risk", "Level", "Was due", "Overdue"],
        lambda row: [
            row.client_reference,
            row.kind,
            row.level,
            row.review_due_on.isoformat(),
            f"{row.overdue_days}d",
        ],
    )
    return (
        f"{body}\n  {report.reviews} reviews are past their date for {report.clients} clients "
        f"as of {report.as_of.isoformat()}, {report.high} of them high"
    )


def risk_review_lapsed_csv(report: RiskReviewLapsed) -> str:
    """The same rows as a file."""
    return csv_text(
        ["client_reference", "kind", "level", "review_due_on", "overdue_days"],
        [
            [
                row.client_reference,
                row.kind,
                row.level,
                row.review_due_on.isoformat(),
                str(row.overdue_days),
            ]
            for row in report.rows
        ],
    )
