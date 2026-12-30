"""How the client base splits across contracts, as a table and as a file."""

from __future__ import annotations

from collections.abc import Sequence

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.client_mix import FunderMix


def client_mix_text(rows: Sequence[FunderMix]) -> str:
    """Each contract with its clients and the care their plans ask for."""
    body = listing(
        rows,
        "No active client is on a contract.",
        ["Funder", "Clients", "Minutes a week", "Minutes a client"],
        lambda row: [
            row.funder_reference,
            str(row.clients),
            str(row.planned_minutes_per_week),
            str(row.minutes_per_client),
        ],
    )
    return f"{body}\n  {sum(row.clients for row in rows)} clients across {len(rows)} contracts"


def client_mix_csv(rows: Sequence[FunderMix]) -> str:
    """The same rows as a file, one contract each."""
    return csv_text(
        ["funder", "clients", "planned_minutes_per_week", "minutes_per_client"],
        [
            [
                row.funder_reference,
                str(row.clients),
                str(row.planned_minutes_per_week),
                str(row.minutes_per_client),
            ]
            for row in rows
        ],
    )
