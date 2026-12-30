"""Unanswered complaints, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.complaint_unanswered import ComplaintUnanswered


def complaint_unanswered_text(report: ComplaintUnanswered) -> str:
    """Every unanswered complaint, the longest wait first."""
    body = listing(
        report.rows,
        "Every complaint has an answer as of that day.",
        ["Complaint", "Received", "Raised by", "Acknowledged", "Waiting"],
        lambda row: [
            row.reference,
            row.received_on.isoformat(),
            row.raised_by,
            "yes" if row.acknowledged else "no",
            f"{row.waiting_days}d",
        ],
    )
    return (
        f"{body}\n  {report.complaints} complaints have no answer as of "
        f"{report.as_of.isoformat()}, {report.unacknowledged} of them not acknowledged"
    )


def complaint_unanswered_csv(report: ComplaintUnanswered) -> str:
    """The same rows as a file."""
    return csv_text(
        ["reference", "received_on", "raised_by", "acknowledged", "waiting_days"],
        [
            [
                row.reference,
                row.received_on.isoformat(),
                row.raised_by,
                "yes" if row.acknowledged else "no",
                str(row.waiting_days),
            ]
            for row in report.rows
        ],
    )
