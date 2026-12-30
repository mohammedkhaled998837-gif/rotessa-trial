"""Clients with nobody to ring, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.client_no_contact import ClientNoContact


def client_no_contact_text(report: ClientNoContact) -> str:
    """By reference."""
    body = listing(
        report.rows,
        "Every active client has somebody to ring.",
        ["Client", "Name", "Funder", "Contacts"],
        lambda row: [
            row.client_reference,
            row.client_name,
            row.funder_reference,
            str(row.contacts),
        ],
    )
    return (
        f"{body}\n  {report.clients} of {report.active_clients} active clients have no "
        f"emergency contact ({report.share}%)"
    )


def client_no_contact_csv(report: ClientNoContact) -> str:
    """The same rows as a file."""
    return csv_text(
        ["client_reference", "client_name", "funder_reference", "contacts"],
        [
            [
                row.client_reference,
                row.client_name,
                row.funder_reference,
                str(row.contacts),
            ]
            for row in report.rows
        ],
    )
