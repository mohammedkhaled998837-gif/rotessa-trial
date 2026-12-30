"""Funders with nothing issued, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.funder_dormant import FunderDormant


def _share(value: float | None) -> str:
    """A share of the funders on the books, or a dash when there are none."""
    return "-" if value is None else f"{value:.0%}"


def funder_dormant_text(report: FunderDormant) -> str:
    """Every funder with nothing issued in the window."""
    body = listing(
        report.rows,
        "Every funder on the books had an invoice issued in the window.",
        ["Funder"],
        lambda row: [row.funder_reference],
    )
    return (
        f"{body}\n  {report.dormant} of {report.funders_on_books} funders issued nothing "
        f"({_share(report.share)} of the books)"
    )


def funder_dormant_csv(report: FunderDormant) -> str:
    """The same rows as a file."""
    return csv_text(["funder_reference"], [[row.funder_reference] for row in report.rows])
