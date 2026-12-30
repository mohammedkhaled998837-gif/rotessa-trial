"""Complaints with no client attached, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.complaint_no_client import ComplaintNoClient


def complaint_no_client_text(report: ComplaintNoClient) -> str:
    """The oldest first."""
    body = listing(
        report.rows,
        "Every complaint names the client it is about.",
        ["Complaint", "Received", "Raised by", "State"],
        lambda row: [
            row.reference,
            row.received_on.isoformat(),
            row.raised_by,
            row.state,
        ],
    )
    return f"{body}\n  {report.complaints} complaints are attached to no client"


def complaint_no_client_csv(report: ComplaintNoClient) -> str:
    """The same rows as a file."""
    return csv_text(
        ["reference", "received_on", "raised_by", "state"],
        [
            [row.reference, row.received_on.isoformat(), row.raised_by, row.state]
            for row in report.rows
        ],
    )
