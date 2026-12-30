"""Unassigned rota hours, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.unassigned_hours import UnassignedHours


def _share(value: float | None) -> str:
    """A share of the month's visits, or a dash when nothing was due."""
    return "-" if value is None else f"{value:.0%}"


def unassigned_hours_text(report: UnassignedHours) -> str:
    """The months of the window and what had nobody on it."""
    body = listing(
        report.months,
        "No visit was due in the window.",
        ["Month", "Unassigned", "Hours", "Clients", "Share of visits"],
        lambda month: [
            month.month_start.isoformat()[:7],
            str(month.unassigned),
            f"{month.hours:.1f}",
            str(month.clients),
            _share(month.share),
        ],
    )
    return f"{body}\n  {report.minutes / 60:.1f} hours had nobody booked across the window"


def unassigned_hours_csv(report: UnassignedHours) -> str:
    """The same months as a file."""
    return csv_text(
        ["month", "unassigned", "minutes", "hours", "clients", "visits", "share"],
        [
            [
                month.month_start.isoformat()[:7],
                str(month.unassigned),
                str(month.minutes),
                f"{month.hours:.2f}",
                str(month.clients),
                str(month.visits),
                "" if month.share is None else f"{month.share:.3f}",
            ]
            for month in report.months
        ],
    )
