"""Chasing pace, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.reminder_pace import ReminderPace


def _per_invoice(value: float | None) -> str:
    """Reminders an invoice took, or a dash when nothing was chased."""
    return "-" if value is None else f"{value:.1f}"


def reminder_pace_text(report: ReminderPace) -> str:
    """The months of the window and how hard each chased."""
    body = listing(
        report.months,
        "No reminder was sent in the window.",
        ["Month", "Reminders", "Invoices chased", "Per invoice", "Busiest route"],
        lambda month: [
            month.month_start.isoformat()[:7],
            str(month.reminders),
            str(month.invoices),
            _per_invoice(month.per_invoice),
            "-" if month.busiest is None else month.busiest,
        ],
    )
    return f"{body}\n  {report.reminders} reminders sent across the window"


def reminder_pace_csv(report: ReminderPace) -> str:
    """The same months as a file, one row per route."""
    rows: list[list[str]] = []
    for month in report.months:
        if not month.channels:
            rows.append([month.month_start.isoformat()[:7], "", "0", str(month.invoices), ""])
            continue
        for channel, count in month.channels:
            rows.append(
                [
                    month.month_start.isoformat()[:7],
                    channel,
                    str(count),
                    str(month.invoices),
                    "" if month.per_invoice is None else f"{month.per_invoice:.2f}",
                ]
            )
    return csv_text(["month", "channel", "reminders", "invoices", "per_invoice"], rows)
