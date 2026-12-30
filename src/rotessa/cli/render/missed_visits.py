"""Missed visits, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.missed_visits import MissedVisits


def _share(value: float | None) -> str:
    """A share of the month's visits, or a dash when nothing was due."""
    return "-" if value is None else f"{value:.0%}"


def missed_visits_text(report: MissedVisits) -> str:
    """The months of the window and what never happened."""
    body = listing(
        report.months,
        "No visit was due in the window.",
        ["Month", "Missed", "Hours", "Clients", "Share of visits"],
        lambda month: [
            month.month_start.isoformat()[:7],
            str(month.missed),
            f"{month.hours:.1f}",
            str(month.clients),
            _share(month.share),
        ],
    )
    return (
        f"{body}\n  {report.missed} visits never happened, {report.minutes / 60:.1f} hours, "
        f"as of {report.as_of.isoformat()}"
    )


def missed_visits_csv(report: MissedVisits) -> str:
    """The same months as a file."""
    return csv_text(
        ["month", "missed", "minutes", "hours", "clients", "visits", "share"],
        [
            [
                month.month_start.isoformat()[:7],
                str(month.missed),
                str(month.minutes),
                f"{month.hours:.2f}",
                str(month.clients),
                str(month.visits),
                "" if month.share is None else f"{month.share:.3f}",
            ]
            for month in report.months
        ],
    )
