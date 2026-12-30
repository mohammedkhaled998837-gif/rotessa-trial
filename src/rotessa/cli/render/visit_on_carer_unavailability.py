"""Visits booked on a day their carer cannot work."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.visit_on_carer_unavailability import VisitOnUnavailabilityReport


def visit_on_carer_unavailability_text(report: VisitOnUnavailabilityReport) -> str:
    """By day."""
    body = listing(
        report.rows,
        "Every visit is booked on a day its carer can work.",
        ["Day", "Carer", "Client", "Unavailable from", "To", "Reason"],
        lambda row: [
            row.visit_date.isoformat(),
            row.carer_reference,
            row.client_reference,
            row.starts_on.isoformat(),
            row.ends_on.isoformat(),
            row.reason,
        ],
    )
    return (
        f"{body}\n  {report.visits} visits across {report.carers} carers and "
        f"{report.clients} clients are booked on a day the carer cannot work"
    )


def visit_on_carer_unavailability_csv(report: VisitOnUnavailabilityReport) -> str:
    """The same rows as a file."""
    return csv_text(
        [
            "visit_id",
            "visit_date",
            "carer_reference",
            "client_reference",
            "starts_on",
            "ends_on",
            "reason",
        ],
        [
            [
                row.visit_id,
                row.visit_date.isoformat(),
                row.carer_reference,
                row.client_reference,
                row.starts_on.isoformat(),
                row.ends_on.isoformat(),
                row.reason,
            ]
            for row in report.rows
        ],
    )
