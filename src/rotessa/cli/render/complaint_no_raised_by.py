"""Complaints with nobody attached, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.complaint_no_raised_by import ComplaintNoRaisedBy


def complaint_no_raised_by_text(report: ComplaintNoRaisedBy) -> str:
    """The earliest received first."""
    body = listing(
        report.rows,
        "Every complaint says who raised it.",
        ["Complaint", "Client", "Received", "State"],
        lambda row: [
            row.reference,
            row.client_reference,
            row.received_on.isoformat(),
            row.state,
        ],
    )
    return (
        f"{body}\n  {report.complaints} of {report.received} complaints received do not say who "
        "raised them"
    )


def complaint_no_raised_by_csv(report: ComplaintNoRaisedBy) -> str:
    """The same rows as a file."""
    return csv_text(
        ["reference", "client_reference", "received_on", "state", "summary"],
        [
            [
                row.reference,
                row.client_reference,
                row.received_on.isoformat(),
                row.state,
                row.summary,
            ]
            for row in report.rows
        ],
    )
