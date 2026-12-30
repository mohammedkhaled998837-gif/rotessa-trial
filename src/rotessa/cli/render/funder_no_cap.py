"""Funders with no weekly cap, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.funder_no_cap import FunderNoCap


def funder_no_cap_text(report: FunderNoCap) -> str:
    """The most clients first."""
    body = listing(
        report.rows,
        "Every funder has a weekly cap.",
        ["Funder", "Name", "Clients"],
        lambda row: [row.funder_reference, row.funder_name, str(row.clients)],
    )
    return f"{body}\n  {report.funders} funders have no weekly cap agreed"


def funder_no_cap_csv(report: FunderNoCap) -> str:
    """The same rows as a file."""
    return csv_text(
        ["funder_reference", "funder_name", "clients"],
        [[row.funder_reference, row.funder_name, str(row.clients)] for row in report.rows],
    )
