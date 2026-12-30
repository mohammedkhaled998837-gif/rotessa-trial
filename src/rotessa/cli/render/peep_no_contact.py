"""Refuge plans with nobody to ring, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.peep_no_contact import PeepNoContact


def peep_no_contact_text(report: PeepNoContact) -> str:
    """The plans, by client reference."""
    body = listing(
        report.rows,
        "Every refuge plan names somebody to ring.",
        ["Client", "Name", "Reviewed", "Contact", "Number"],
        lambda row: [
            row.client_reference,
            row.client_name,
            row.reviewed_on.isoformat(),
            "named" if row.has_name else "missing",
            "on file" if row.has_phone else "missing",
        ],
    )
    return (
        f"{body}\n  {report.without_contact} of {report.plans} refuge plans have nobody "
        f"to ring, {report.no_number} of them with no number"
    )


def peep_no_contact_csv(report: PeepNoContact) -> str:
    """The same rows as a file."""
    return csv_text(
        ["client_reference", "client_name", "reviewed_on", "has_name", "has_phone"],
        [
            [
                row.client_reference,
                row.client_name,
                row.reviewed_on.isoformat(),
                "yes" if row.has_name else "no",
                "yes" if row.has_phone else "no",
            ]
            for row in report.rows
        ],
    )
