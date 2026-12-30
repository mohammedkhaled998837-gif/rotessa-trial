"""Clients with no risk assessment, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.risk_none import RiskNone


def _share(value: float | None) -> str:
    """A share of the clients on the books, or a dash when there are none."""
    return "-" if value is None else f"{value:.0%}"


def risk_none_text(report: RiskNone) -> str:
    """Every client with nothing on the risk record."""
    body = listing(
        report.rows,
        "Every client has a risk assessment on record.",
        ["Client"],
        lambda row: [row.client_reference],
    )
    return (
        f"{body}\n  {report.clients} of {report.clients_on_books} clients have no risk "
        f"assessment ({_share(report.share)} of the books)"
    )


def risk_none_csv(report: RiskNone) -> str:
    """The same rows as a file."""
    return csv_text(["client_reference"], [[row.client_reference] for row in report.rows])
