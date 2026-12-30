"""Carer days lost to absence, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.absence_days import AbsenceDays


def _average(value: float | None) -> str:
    """An average length in days, or a dash when nothing was lost."""
    return "-" if value is None else f"{value:.1f}"


def absence_days_text(report: AbsenceDays) -> str:
    """The months of the window and the days each lost."""
    body = listing(
        report.months,
        "No absence was recorded in the window.",
        ["Month", "Absences", "Days lost", "Carers away", "Still open", "Average days"],
        lambda month: [
            month.month_start.isoformat()[:7],
            str(month.absences),
            str(month.days_lost),
            str(month.carers),
            str(month.open_absences),
            _average(month.average_days),
        ],
    )
    return f"{body}\n  {report.days_lost} carer days lost across the window"


def absence_days_csv(report: AbsenceDays) -> str:
    """The same months as a file."""
    return csv_text(
        ["month", "absences", "days_lost", "carers", "open_absences", "average_days"],
        [
            [
                month.month_start.isoformat()[:7],
                str(month.absences),
                str(month.days_lost),
                str(month.carers),
                str(month.open_absences),
                "" if month.average_days is None else f"{month.average_days:.1f}",
            ]
            for month in report.months
        ],
    )
