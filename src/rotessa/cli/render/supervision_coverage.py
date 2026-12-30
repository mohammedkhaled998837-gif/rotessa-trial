"""How much of the team was supervised, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, percent
from rotessa.cli.render.collection import csv_text
from rotessa.domain.supervision_coverage import SupervisionCoverage


def supervision_coverage_text(report: SupervisionCoverage) -> str:
    """Each month's conversations against the team on the books."""
    body = listing(
        report.rows,
        "No supervision was held in the window.",
        ["Month", "Conversations", "Carers", "On books", "Covered"],
        lambda row: [
            row.month_start.isoformat()[:7],
            str(row.conversations),
            str(row.carers_supervised),
            str(row.carers_on_books),
            percent(row.covered_bp),
        ],
    )
    return f"{body}\n  {report.conversations} conversations across the window"


def supervision_coverage_csv(report: SupervisionCoverage) -> str:
    """The same rows as a file, one month each."""
    return csv_text(
        ["month", "conversations", "carers_supervised", "carers_on_books", "covered_bp"],
        [
            [
                row.month_start.isoformat()[:7],
                str(row.conversations),
                str(row.carers_supervised),
                str(row.carers_on_books),
                str(row.covered_bp),
            ]
            for row in report.rows
        ],
    )
