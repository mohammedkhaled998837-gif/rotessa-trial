"""Incident severity by month, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.incident_severity import IncidentSeverityMix


def _share(value: float | None) -> str:
    """A share of the month's incidents, or a dash for a quiet month."""
    return "-" if value is None else f"{value:.0%}"


def incident_severity_text(report: IncidentSeverityMix) -> str:
    """The months of the window and how serious each was."""
    body = listing(
        report.months,
        "No incident was recorded in the window.",
        ["Month", "Incidents", "High", "Medium", "Low", "Clients", "High share"],
        lambda month: [
            month.month_start.isoformat()[:7],
            str(month.incidents),
            str(month.high),
            str(month.medium),
            str(month.low),
            str(month.clients),
            _share(month.high_share),
        ],
    )
    return f"{body}\n  {report.high} high incidents across the window"


def incident_severity_csv(report: IncidentSeverityMix) -> str:
    """The same months as a file."""
    return csv_text(
        ["month", "incidents", "high", "medium", "low", "clients", "high_share"],
        [
            [
                month.month_start.isoformat()[:7],
                str(month.incidents),
                str(month.high),
                str(month.medium),
                str(month.low),
                str(month.clients),
                "" if month.high_share is None else f"{month.high_share:.3f}",
            ]
            for month in report.months
        ],
    )
