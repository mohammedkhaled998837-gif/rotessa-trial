"""The visits that were called off, as a table and as a file."""

from __future__ import annotations

from collections.abc import Sequence

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.cancellations import (
    CancellationReason,
    CancellationSummary,
    CancelledVisit,
    ClientCancellations,
)


def cancellations_text(rows: Sequence[CancelledVisit], summary: CancellationSummary) -> str:
    """Each visit called off, and what the window's cancellations came to."""
    body = listing(
        rows,
        "No visits were cancelled in the window.",
        ["Client", "Date", "Minutes", "Reason"],
        lambda row: [
            row.client_reference,
            row.visit_date.isoformat(),
            str(row.minutes),
            row.reason,
        ],
    )
    return (
        f"{body}\n  {summary.visits} cancelled, {summary.minutes} minutes "
        f"({summary.average_minutes} on average)"
    )


def cancellations_csv(rows: Sequence[CancelledVisit]) -> str:
    """The same rows as a file, one visit each."""
    return csv_text(
        ["client", "date", "minutes", "reason"],
        [
            [row.client_reference, row.visit_date.isoformat(), str(row.minutes), row.reason]
            for row in rows
        ],
    )


def reasons_text(reasons: Sequence[CancellationReason]) -> str:
    """The same cancellations by the reason given, the most care lost first."""
    return listing(
        reasons,
        "No visits were cancelled in the window.",
        ["Reason", "Visits", "Minutes"],
        lambda reason: [reason.reason, str(reason.visits), str(reason.minutes)],
    )


def reasons_csv(reasons: Sequence[CancellationReason]) -> str:
    """The same reasons as a file, one row each."""
    return csv_text(
        ["reason", "visits", "minutes"],
        [[reason.reason, str(reason.visits), str(reason.minutes)] for reason in reasons],
    )


def by_client_text(rows: Sequence[ClientCancellations]) -> str:
    """The same cancellations per client, the most minutes lost first."""
    return listing(
        rows,
        "No visits were cancelled in the window.",
        ["Client", "Visits", "Minutes"],
        lambda row: [row.client_reference, str(row.visits), str(row.minutes)],
    )


def by_client_csv(rows: Sequence[ClientCancellations]) -> str:
    """The same clients as a file, one row each."""
    return csv_text(
        ["client", "visits", "minutes"],
        [[row.client_reference, str(row.visits), str(row.minutes)] for row in rows],
    )
