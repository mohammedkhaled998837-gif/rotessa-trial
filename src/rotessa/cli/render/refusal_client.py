"""Refusals by client, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.refusal_client import RefusalClient


def _share(value: float | None) -> str:
    """A share of the client's doses, or a dash when nothing was recorded."""
    return "-" if value is None else f"{value:.0%}"


def refusal_client_text(report: RefusalClient) -> str:
    """Every client who refused, the most refusals first."""
    body = listing(
        report.rows,
        "No client refused a dose in the window.",
        ["Client", "Refused", "Doses", "Share"],
        lambda row: [
            row.client_reference,
            str(row.refused),
            str(row.doses),
            _share(row.share),
        ],
    )
    return f"{body}\n  {report.refused} doses refused by {report.clients} clients"


def refusal_client_csv(report: RefusalClient) -> str:
    """The same rows as a file."""
    return csv_text(
        ["client_reference", "refused", "doses", "share"],
        [
            [
                row.client_reference,
                str(row.refused),
                str(row.doses),
                "" if row.share is None else f"{row.share:.3f}",
            ]
            for row in report.rows
        ],
    )
