"""Where the clients are, as a table and as a file."""

from __future__ import annotations

from collections.abc import Sequence

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.client_density import AreaClients


def client_density_text(rows: Sequence[AreaClients]) -> str:
    """Each district with its clients and the care their plans ask for."""
    body = listing(
        rows,
        "No active client has a postcode on file.",
        ["Area", "Clients", "Minutes a week", "Minutes a client"],
        lambda row: [
            row.area,
            str(row.clients),
            str(row.planned_minutes_per_week),
            str(row.minutes_per_client),
        ],
    )
    return f"{body}\n  {sum(row.clients for row in rows)} clients in {len(rows)} areas"


def client_density_csv(rows: Sequence[AreaClients]) -> str:
    """The same rows as a file, one area each."""
    return csv_text(
        ["area", "clients", "planned_minutes_per_week", "minutes_per_client"],
        [
            [
                row.area,
                str(row.clients),
                str(row.planned_minutes_per_week),
                str(row.minutes_per_client),
            ]
            for row in rows
        ],
    )
