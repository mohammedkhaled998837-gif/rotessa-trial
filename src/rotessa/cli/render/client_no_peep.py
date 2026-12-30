"""Active clients with no evacuation plan, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.client_no_peep import ClientNoPeep


def client_no_peep_text(report: ClientNoPeep) -> str:
    """By reference."""
    body = listing(
        report.rows,
        "Every active client has an evacuation plan.",
        ["Client", "Name", "Funder"],
        lambda row: [row.client_reference, row.client_name, row.funder_reference],
    )
    return (
        f"{body}\n  {report.clients} of {report.active_clients} active clients have no "
        f"evacuation plan ({report.share}%)"
    )


def client_no_peep_csv(report: ClientNoPeep) -> str:
    """The same rows as a file."""
    return csv_text(
        ["client_reference", "client_name", "funder_reference"],
        [[row.client_reference, row.client_name, row.funder_reference] for row in report.rows],
    )
