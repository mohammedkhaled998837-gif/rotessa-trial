"""What kind of incident each month held, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.incident_category_mix import CategoryMonth, IncidentCategoryMix


def incident_category_mix_text(report: IncidentCategoryMix) -> str:
    """The months of the window and what carried each."""
    body = listing(
        report.months,
        "No incident was recorded in the window.",
        ["Month", "Incidents", "Clients", "Falls", "Medication", "Other", "Carried by"],
        lambda month: [
            month.month_start.isoformat()[:7],
            str(month.incidents),
            str(month.clients),
            str(_count(month, "fall")),
            str(_count(month, "medication")),
            str(month.incidents - _count(month, "fall") - _count(month, "medication")),
            "-" if month.worst_category is None else month.worst_category,
        ],
    )
    return f"{body}\n  {report.incidents} incidents across the window"


def _count(month: CategoryMonth, category: str) -> int:
    """How many incidents of one kind the month held."""
    return dict(month.categories).get(category, 0)


def incident_category_mix_csv(report: IncidentCategoryMix) -> str:
    """The same months as a file, one row per kind."""
    rows: list[list[str]] = []
    for month in report.months:
        if not month.categories:
            rows.append([month.month_start.isoformat()[:7], "", "0", str(month.clients)])
            continue
        for category, count in month.categories:
            rows.append(
                [month.month_start.isoformat()[:7], category, str(count), str(month.clients)]
            )
    return csv_text(["month", "category", "incidents", "clients"], rows)
