"""How long each client's care was suspended, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.client_pauses import PauseBook


def _hours(minutes: int) -> str:
    """Minutes as hours and minutes, the way a rota is read."""
    return f"{minutes // 60}.{minutes % 60:02d}"


def client_pauses_text(report: PauseBook) -> str:
    """Each client's pauses, the days they took and the visits they cancelled."""
    body = listing(
        report.rows,
        "No client's care paused in the window.",
        ["Client", "Pauses", "Days", "Longest", "Cancelled", "Hours"],
        lambda row: [
            f"{row.client_name} ({row.client_reference})",
            str(row.pauses),
            str(row.days),
            f"{row.longest_days} days",
            str(row.cancelled_visits),
            _hours(row.cancelled_minutes),
        ],
    )
    return (
        f"{body}\n  {report.days} paused days across {len(report.rows)} clients, "
        f"{report.cancelled_visits} visits cancelled on them"
    )


def client_pauses_csv(report: PauseBook) -> str:
    """The same rows as a file, one client each."""
    return csv_text(
        [
            "client_reference",
            "client_name",
            "pauses",
            "days",
            "longest_days",
            "cancelled_visits",
            "cancelled_minutes",
        ],
        [
            [
                row.client_reference,
                row.client_name,
                str(row.pauses),
                str(row.days),
                str(row.longest_days),
                str(row.cancelled_visits),
                str(row.cancelled_minutes),
            ]
            for row in report.rows
        ],
    )
