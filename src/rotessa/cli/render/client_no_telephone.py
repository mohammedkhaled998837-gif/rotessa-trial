"""Clients with no number, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.client_no_telephone import ClientNoTelephone


def client_no_telephone_text(report: ClientNoTelephone) -> str:
    """By reference."""
    body = listing(
        report.rows,
        "Every active client has a number.",
        ["Client", "Name", "Funder"],
        lambda row: [row.client_reference, row.client_name, row.funder_reference],
    )
    return (
        f"{body}\n  {report.clients} of {report.active_clients} active clients have no "
        f"telephone number ({report.share}%)"
    )


def client_no_telephone_csv(report: ClientNoTelephone) -> str:
    """The same rows as a file."""
    return csv_text(
        ["client_reference", "client_name", "funder_reference"],
        [[row.client_reference, row.client_name, row.funder_reference] for row in report.rows],
    )
