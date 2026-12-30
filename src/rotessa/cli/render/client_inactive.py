"""Clients with nothing in the window, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.client_inactive import ClientInactive


def _share(value: float | None) -> str:
    """A share of the clients on the books, or a dash when there are none."""
    return "-" if value is None else f"{value:.0%}"


def client_inactive_text(report: ClientInactive) -> str:
    """Every client with nothing in the window."""
    body = listing(
        report.rows,
        "Every client on the books had a visit in the window.",
        ["Client"],
        lambda row: [row.client_reference],
    )
    return (
        f"{body}\n  {report.inactive} of {report.clients_on_books} clients had nothing "
        f"({_share(report.share)} of the books)"
    )


def client_inactive_csv(report: ClientInactive) -> str:
    """The same rows as a file."""
    return csv_text(
        ["client_reference"],
        [[row.client_reference] for row in report.rows],
    )
