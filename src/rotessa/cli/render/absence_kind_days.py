"""Absence days by kind, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.absence_kind_days import AbsenceKindDays
from rotessa.specs.enums import AbsenceKind


def absence_kind_days_text(report: AbsenceKindDays) -> str:
    """The months of the window and what took the days."""
    body = listing(
        report.months,
        "No absence was recorded in the window.",
        ["Month", "Days lost", "Sickness", "Injury", "Other", "Worst"],
        lambda month: [
            month.month_start.isoformat()[:7],
            str(month.days),
            str(month.days_for(AbsenceKind.SICKNESS)),
            str(month.days_for(AbsenceKind.INJURY)),
            str(
                month.days
                - month.days_for(AbsenceKind.SICKNESS)
                - month.days_for(AbsenceKind.INJURY)
            ),
            "-" if month.worst_kind is None else month.worst_kind,
        ],
    )
    return f"{body}\n  {report.days} carer days lost across the window"


def absence_kind_days_csv(report: AbsenceKindDays) -> str:
    """The same months as a file, one row per kind."""
    rows: list[list[str]] = []
    for month in report.months:
        if not month.kinds:
            rows.append([month.month_start.isoformat()[:7], "", "0"])
            continue
        for kind, days in month.kinds:
            rows.append([month.month_start.isoformat()[:7], kind, str(days)])
    return csv_text(["month", "kind", "days"], rows)
