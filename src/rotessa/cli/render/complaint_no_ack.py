"""Complaints nobody acknowledged, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.complaint_no_ack import ComplaintNoAck


def complaint_no_ack_text(report: ComplaintNoAck) -> str:
    """The longest wait first."""
    body = listing(
        report.rows,
        "Every complaint was acknowledged.",
        ["Complaint", "Received", "Days waiting", "Answered"],
        lambda row: [
            row.reference,
            row.received_on.isoformat(),
            str(row.days_waiting),
            "yes" if row.answered else "no",
        ],
    )
    return f"{body}\n  {report.complaints} complaints were never acknowledged"


def complaint_no_ack_csv(report: ComplaintNoAck) -> str:
    """The same rows as a file."""
    return csv_text(
        ["reference", "received_on", "days_waiting", "answered"],
        [
            [
                row.reference,
                row.received_on.isoformat(),
                str(row.days_waiting),
                "yes" if row.answered else "no",
            ]
            for row in report.rows
        ],
    )
