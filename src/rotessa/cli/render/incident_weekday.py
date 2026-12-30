"""Incidents by day of the week, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.incident_weekday import WeekdayIncidentReport


def incident_weekday_text(report: WeekdayIncidentReport) -> str:
    """Each weekday, Monday first, with its incidents and how serious they were."""
    body = listing(
        report.days,
        "No incident in the window.",
        ["Weekday", "Incidents", "Serious"],
        lambda day: [day.weekday, str(day.incidents), str(day.high)],
    )
    return f"{body}\n  {report.incidents} incidents, {report.high} of them serious"


def incident_weekday_csv(report: WeekdayIncidentReport) -> str:
    """The same rows as a file, one weekday each."""
    return csv_text(
        ["weekday", "low", "medium", "high"],
        [[day.weekday, str(day.low), str(day.medium), str(day.high)] for day in report.days],
    )
