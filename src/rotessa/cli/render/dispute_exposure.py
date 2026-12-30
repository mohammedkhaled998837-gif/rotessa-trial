"""What is held in open queries, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.dispute_exposure import DisputeExposure


def dispute_exposure_text(report: DisputeExposure) -> str:
    """Each contract's open queries, what they hold and how old the oldest is."""
    body = listing(
        report.rows,
        "No query is open against any contract.",
        ["Contract", "Queries", "Held", "Oldest"],
        lambda row: [
            row.funder_reference,
            str(row.disputes),
            money(row.amount_cents),
            f"{row.oldest_days} days",
        ],
    )
    return (
        f"{body}\n  {money(report.amount_cents)} held across {report.disputes} queries "
        "the funders have not settled"
    )


def dispute_exposure_csv(report: DisputeExposure) -> str:
    """The same rows as a file, one contract each."""
    return csv_text(
        ["funder_reference", "disputes", "amount_cents", "oldest_days"],
        [
            [
                row.funder_reference,
                str(row.disputes),
                str(row.amount_cents),
                str(row.oldest_days),
            ]
            for row in report.rows
        ],
    )
