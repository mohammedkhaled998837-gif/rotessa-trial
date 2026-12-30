"""Complaints whose dates run backwards, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.complaint_out_of_order import ComplaintOutOfOrderReport


def complaint_out_of_order_text(report: ComplaintOutOfOrderReport) -> str:
    """The earliest first."""
    body = listing(
        report.rows,
        "Every complaint's dates run forwards.",
        ["Complaint", "Received", "Acknowledged", "Answered", "Closed", "What is wrong"],
        lambda row: [
            row.reference,
            row.received_on.isoformat(),
            "" if row.acknowledged_on is None else row.acknowledged_on.isoformat(),
            "" if row.responded_on is None else row.responded_on.isoformat(),
            "" if row.closed_on is None else row.closed_on.isoformat(),
            row.what_is_wrong,
        ],
    )
    return (
        f"{body}\n  {report.complaints} of {report.received} complaints have dates that run "
        "backwards"
    )


def complaint_out_of_order_csv(report: ComplaintOutOfOrderReport) -> str:
    """The same rows as a file."""
    return csv_text(
        ["reference", "received_on", "acknowledged_on", "responded_on", "closed_on", "problem"],
        [
            [
                row.reference,
                row.received_on.isoformat(),
                "" if row.acknowledged_on is None else row.acknowledged_on.isoformat(),
                "" if row.responded_on is None else row.responded_on.isoformat(),
                "" if row.closed_on is None else row.closed_on.isoformat(),
                row.what_is_wrong,
            ]
            for row in report.rows
        ],
    )
