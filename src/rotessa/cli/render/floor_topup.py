"""Floor top-up, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.floor_topup import FloorTopupReport


def floor_topup_text(report: FloorTopupReport) -> str:
    """Worst week first, because that is the money worth chasing."""
    body = listing(
        report.rows,
        "No week in that window came in under its floor.",
        ["Funder", "Week", "Short by", "Rate", "Worth"],
        lambda row: [
            row.funder_reference,
            row.week_start.isoformat(),
            f"{row.shortfall_minutes} min",
            f"{row.rate_cents / 100:.2f}",
            f"{row.value_cents / 100:.2f}",
        ],
    )
    return (
        f"{body}\n  {report.weeks} weeks under the floor across {report.funders} contracts, "
        f"{report.minutes} minutes worth {report.value_cents / 100:.2f}"
    )


def floor_topup_csv(report: FloorTopupReport) -> str:
    """The same rows as a file."""
    return csv_text(
        [
            "funder_reference",
            "week_start",
            "shortfall_minutes",
            "rate_cents",
            "value_cents",
        ],
        [
            [
                row.funder_reference,
                row.week_start.isoformat(),
                str(row.shortfall_minutes),
                str(row.rate_cents),
                str(row.value_cents),
            ]
            for row in report.rows
        ],
    )
