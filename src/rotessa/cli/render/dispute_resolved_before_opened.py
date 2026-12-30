"""Disputes resolved before they were opened."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.dispute_resolved_before_opened import (
    DisputeResolvedBeforeOpenedReport,
)


def dispute_resolved_before_opened_text(report: DisputeResolvedBeforeOpenedReport) -> str:
    """By the day the query was opened."""
    body = listing(
        report.rows,
        "Every query is resolved on or after the day it was opened.",
        ["Opened", "Resolved", "Invoice", "Funder", "Amount", "Days backwards"],
        lambda row: [
            row.opened_on.isoformat(),
            row.resolved_on.isoformat(),
            row.number,
            row.funder_reference,
            money(row.amount_cents),
            str(row.days_backwards),
        ],
    )
    return (
        f"{body}\n  {report.disputes} queries worth {money(report.amount_cents)} record being "
        "resolved before they were opened"
    )


def dispute_resolved_before_opened_csv(
    report: DisputeResolvedBeforeOpenedReport,
) -> str:
    """The same rows as a file."""
    return csv_text(
        ["dispute_id", "number", "funder_reference", "amount_cents", "opened_on", "resolved_on"],
        [
            [
                row.dispute_id,
                row.number,
                row.funder_reference,
                str(row.amount_cents),
                row.opened_on.isoformat(),
                row.resolved_on.isoformat(),
            ]
            for row in report.rows
        ],
    )
