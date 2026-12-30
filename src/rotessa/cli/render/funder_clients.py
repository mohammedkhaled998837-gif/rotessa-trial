"""How many clients each contract carries, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.funder_clients import FunderClients


def _hours(minutes: int) -> str:
    """Minutes as hours and minutes, the way a rota is read."""
    return f"{minutes // 60}.{minutes % 60:02d}"


def funder_clients_text(report: FunderClients) -> str:
    """Each contract's clients, the week they ask for and what an average client is worth."""
    body = listing(
        report.rows,
        "No contracts on the books.",
        ["Contract", "Clients", "A week", "Worth", "Each"],
        lambda row: [
            f"{row.funder_name} ({row.funder_reference})",
            str(row.clients),
            _hours(row.weekly_minutes),
            money(row.weekly_value_cents),
            money(row.average_weekly_value_cents),
        ],
    )
    return (
        f"{body}\n  {report.clients} clients across {len(report.rows)} contracts, "
        f"{money(report.weekly_value_cents)} a week of planned care"
    )


def funder_clients_csv(report: FunderClients) -> str:
    """The same rows as a file, one contract each."""
    return csv_text(
        [
            "funder_reference",
            "funder_name",
            "clients",
            "weekly_minutes",
            "weekly_value_cents",
            "average_weekly_value_cents",
        ],
        [
            [
                row.funder_reference,
                row.funder_name,
                str(row.clients),
                str(row.weekly_minutes),
                str(row.weekly_value_cents),
                str(row.average_weekly_value_cents),
            ]
            for row in report.rows
        ],
    )
