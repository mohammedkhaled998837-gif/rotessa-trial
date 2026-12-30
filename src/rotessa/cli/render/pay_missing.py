"""Carers left off a pay run, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.pay_missing import PayMissing


def pay_missing_text(report: PayMissing) -> str:
    """The most hours first."""
    body = listing(
        report.rows,
        "Every carer with delivered care is on a pay run.",
        ["Carer", "Name", "Visits", "Minutes"],
        lambda row: [row.carer_reference, row.carer_name, str(row.visits), str(row.minutes)],
    )
    return f"{body}\n  {report.carers} carers have no pay line, {report.minutes} minutes of care"


def pay_missing_csv(report: PayMissing) -> str:
    """The same rows as a file."""
    return csv_text(
        ["carer_reference", "carer_name", "visits", "minutes"],
        [
            [row.carer_reference, row.carer_name, str(row.visits), str(row.minutes)]
            for row in report.rows
        ],
    )
