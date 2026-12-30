"""Clients missing a risk assessment, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.risk_missing import RiskMissing


def _share(value: float | None) -> str:
    """A share of the clients on the books, or a dash when there are none."""
    return "-" if value is None else f"{value:.0%}"


def risk_missing_text(report: RiskMissing) -> str:
    """Every client with no assessment of the kind."""
    body = listing(
        report.rows,
        f"Every client has a {report.kind} assessment on record.",
        ["Client"],
        lambda row: [row.client_reference],
    )
    return (
        f"{body}\n  {report.clients} of {report.clients_on_books} clients have no "
        f"{report.kind} assessment ({_share(report.share)} of the books)"
    )


def risk_missing_csv(report: RiskMissing) -> str:
    """The same rows as a file."""
    return csv_text(["client_reference"], [[row.client_reference] for row in report.rows])
