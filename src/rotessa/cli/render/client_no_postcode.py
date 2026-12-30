"""Clients with no postcode, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.client_no_postcode import ClientNoPostcode


def client_no_postcode_text(report: ClientNoPostcode) -> str:
    """The clients, by reference."""
    body = listing(
        report.rows,
        "Every addressed client has a postcode.",
        ["Client", "Name", "Funder", "Address", "Town"],
        lambda row: [
            row.client_reference,
            row.client_name,
            row.funder_reference,
            row.address_line1,
            row.city,
        ],
    )
    return (
        f"{body}\n  {report.clients} of {report.addressed_clients} addressed clients "
        "have no postcode"
    )


def client_no_postcode_csv(report: ClientNoPostcode) -> str:
    """The same rows as a file."""
    return csv_text(
        ["client_reference", "client_name", "funder_reference", "address_line1", "city"],
        [
            [
                row.client_reference,
                row.client_name,
                row.funder_reference,
                row.address_line1,
                row.city,
            ]
            for row in report.rows
        ],
    )
