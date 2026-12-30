"""Care days suspended, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.pause_days import PauseDays


def _average(value: float | None) -> str:
    """An average pause length in days, or a dash when nothing was suspended."""
    return "-" if value is None else f"{value:.1f}"


def pause_days_text(report: PauseDays) -> str:
    """The months of the window and what each had suspended."""
    body = listing(
        report.months,
        "No care was suspended in the window.",
        ["Month", "Pauses", "Days suspended", "Clients", "Average days"],
        lambda month: [
            month.month_start.isoformat()[:7],
            str(month.pauses),
            str(month.days),
            str(month.clients),
            _average(month.average_days),
        ],
    )
    return f"{body}\n  {report.days} client days were suspended across the window"


def pause_days_csv(report: PauseDays) -> str:
    """The same months as a file."""
    return csv_text(
        ["month", "pauses", "days", "clients", "average_days"],
        [
            [
                month.month_start.isoformat()[:7],
                str(month.pauses),
                str(month.days),
                str(month.clients),
                "" if month.average_days is None else f"{month.average_days:.1f}",
            ]
            for month in report.months
        ],
    )
