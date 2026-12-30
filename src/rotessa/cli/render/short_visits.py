"""The visits that stopped early, as a table and as a file."""

from __future__ import annotations

from collections.abc import Sequence

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.short_visits import CarerShortfall, ShortVisit, ShortVisitSummary


def short_visits_text(rows: Sequence[ShortVisit], summary: ShortVisitSummary) -> str:
    """Each short visit with what it lost, and the window's share underneath."""
    body = listing(
        rows,
        "No visit fell short in the window.",
        ["Client", "Carer", "Date", "Booked", "Delivered", "Short", "Reason"],
        lambda row: [
            row.client_reference,
            row.carer_reference,
            row.visit_date.isoformat(),
            str(row.booked_minutes),
            str(row.delivered),
            str(row.shortfall),
            row.reason,
        ],
    )
    return (
        f"{body}\n  {summary.visits} short visits, {summary.shortfall_minutes} minutes missing "
        f"({summary.shortfall_bp / 100:.1f}% of the minutes booked)"
    )


def short_visits_csv(rows: Sequence[ShortVisit]) -> str:
    """The same rows as a file, one visit each."""
    return csv_text(
        ["client", "carer", "date", "booked", "delivered", "short", "reason"],
        [
            [
                row.client_reference,
                row.carer_reference,
                row.visit_date.isoformat(),
                str(row.booked_minutes),
                str(row.delivered),
                str(row.shortfall),
                row.reason,
            ]
            for row in rows
        ],
    )


def by_carer_text(rows: Sequence[CarerShortfall]) -> str:
    """The same visits per carer, the most minutes lost first."""
    return listing(
        rows,
        "No visit fell short in the window.",
        ["Carer", "Visits", "Minutes missing"],
        lambda row: [row.carer_reference, str(row.visits), str(row.shortfall_minutes)],
    )


def by_carer_csv(rows: Sequence[CarerShortfall]) -> str:
    """The same carers as a file, one row each."""
    return csv_text(
        ["carer", "visits", "minutes_missing"],
        [[row.carer_reference, str(row.visits), str(row.shortfall_minutes)] for row in rows],
    )
