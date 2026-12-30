"""Contracts with no payment terms, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.funder_no_terms import FunderNoTerms


def funder_no_terms_text(report: FunderNoTerms) -> str:
    """The contracts, by reference."""
    body = listing(
        report.rows,
        "Every active contract agrees how long it has to pay.",
        ["Funder", "Name", "Rate", "Funded hours"],
        lambda row: [
            row.funder_reference,
            row.funder_name,
            money(row.hourly_rate_cents),
            "" if row.funded_minutes_per_week is None else str(row.funded_minutes_per_week // 60),
        ],
    )
    return (
        f"{body}\n  {report.funders} of {report.active_funders} active contracts agree no days "
        "to pay, so their invoices are due the day they are issued"
    )


def funder_no_terms_csv(report: FunderNoTerms) -> str:
    """The same rows as a file."""
    return csv_text(
        ["funder_reference", "funder_name", "hourly_rate", "funded_minutes_per_week"],
        [
            [
                row.funder_reference,
                row.funder_name,
                f"{row.hourly_rate_cents / 100:.2f}",
                "" if row.funded_minutes_per_week is None else str(row.funded_minutes_per_week),
            ]
            for row in report.rows
        ],
    )
