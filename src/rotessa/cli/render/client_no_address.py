"""Clients missing an address or access notes, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.client_no_address import ClientNoAddress


def client_no_address_text(report: ClientNoAddress) -> str:
    """By reference."""
    body = listing(
        report.rows,
        "Every active client has an address and access notes.",
        ["Client", "Name", "Funder", "Address", "Access"],
        lambda row: [
            row.client_reference,
            row.client_name,
            row.funder_reference,
            "yes" if row.has_address else "missing",
            "yes" if row.has_access_notes else "missing",
        ],
    )
    return (
        f"{body}\n  {report.clients} of {report.active_clients} active clients are missing "
        f"something: {report.no_address} an address, {report.no_access_notes} access notes"
    )


def client_no_address_csv(report: ClientNoAddress) -> str:
    """The same rows as a file."""
    return csv_text(
        ["client_reference", "client_name", "funder_reference", "has_address", "has_access_notes"],
        [
            [
                row.client_reference,
                row.client_name,
                row.funder_reference,
                "yes" if row.has_address else "no",
                "yes" if row.has_access_notes else "no",
            ]
            for row in report.rows
        ],
    )
