"""Contract weeks, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.contract_week import ContractWeekReport


def contract_week_text(report: ContractWeekReport) -> str:
    """Shortfall first, because that is the contract worth opening."""
    body = listing(
        report.rows,
        "No contract has terms in force for that week.",
        ["Funder", "Name", "Floor", "Delivered", "Short by"],
        lambda row: [
            row.funder_reference,
            row.funder_name,
            str(row.minimum_minutes),
            str(row.delivered_minutes),
            str(row.shortfall_minutes),
        ],
    )
    return (
        f"{body}\n  week of {report.week_start.isoformat()}: {len(report.short)} of "
        f"{len(report.rows)} contracts under their floor, {report.shortfall_minutes} minutes short"
    )


def contract_week_csv(report: ContractWeekReport) -> str:
    """The same rows as a file."""
    return csv_text(
        [
            "funder_reference",
            "funder_name",
            "week_start",
            "minimum_minutes",
            "delivered_minutes",
            "shortfall_minutes",
        ],
        [
            [
                row.funder_reference,
                row.funder_name,
                report.week_start.isoformat(),
                str(row.minimum_minutes),
                str(row.delivered_minutes),
                str(row.shortfall_minutes),
            ]
            for row in report.rows
        ],
    )
