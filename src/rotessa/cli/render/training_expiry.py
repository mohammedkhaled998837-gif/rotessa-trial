"""Carer courses running out, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.training_expiry import TrainingExpiry


def training_expiry_text(report: TrainingExpiry) -> str:
    """The months of the window and what runs out in each."""
    body = listing(
        report.months,
        "No course runs out in the window.",
        ["Month", "Courses", "Carers", "Most of them"],
        lambda month: [
            month.month_start.isoformat()[:7],
            str(month.courses),
            str(month.carers),
            "-" if month.worst_kind is None else month.worst_kind,
        ],
    )
    return f"{body}\n  {report.courses} refreshers fall due across the window"


def training_expiry_csv(report: TrainingExpiry) -> str:
    """The same months as a file, one row per course."""
    rows: list[list[str]] = []
    for month in report.months:
        if not month.kinds:
            rows.append([month.month_start.isoformat()[:7], "", "0", "0"])
            continue
        for course, count in month.kinds:
            rows.append([month.month_start.isoformat()[:7], course, str(count), str(month.carers)])
    return csv_text(["month", "course", "courses", "carers"], rows)
