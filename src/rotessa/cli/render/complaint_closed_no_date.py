"""Complaints closed with no closing day, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.complaint_closed_no_date import ComplaintClosedNoDate


def complaint_closed_no_date_text(report: ComplaintClosedNoDate) -> str:
    """By the day the complaint came in."""
    body = listing(
        report.rows,
        "Every closed complaint records the day it closed.",
        ["Received", "Reference", "Client"],
        lambda row: [
            row.received_on.isoformat(),
            row.reference,
            row.client_reference or "-",
        ],
    )
    return f"{body}\n  {report.complaints} closed complaints record no closing day"


def complaint_closed_no_date_csv(report: ComplaintClosedNoDate) -> str:
    """The same rows as a file."""
    return csv_text(
        ["complaint_id", "reference", "client_reference", "received_on"],
        [
            [
                row.complaint_id,
                row.reference,
                row.client_reference or "",
                row.received_on.isoformat(),
            ]
            for row in report.rows
        ],
    )
