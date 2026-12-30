"""Promised safeguarding actions and their pace, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.safeguarding_actions import SafeguardingActions


def _share(value: float | None) -> str:
    """A share of finished actions, or a dash when nothing was finished."""
    return "-" if value is None else f"{value:.0%}"


def safeguarding_actions_text(report: SafeguardingActions) -> str:
    """The months of the window and the pace of each."""
    body = listing(
        report.months,
        "No incidents were recorded in the window.",
        ["Month", "Incidents", "Actions", "Done", "Late", "Outstanding", "On time"],
        lambda month: [
            month.month_start.isoformat()[:7],
            str(month.incidents),
            str(month.actions),
            str(month.done),
            str(month.late),
            str(month.outstanding),
            _share(month.on_time_share),
        ],
    )
    return (
        f"{body}\n  {report.late} actions were done late, "
        f"{len(report.outstanding_actions)} are still outstanding"
    )


def safeguarding_actions_csv(report: SafeguardingActions) -> str:
    """The same months as a file."""
    return csv_text(
        ["month", "incidents", "actions", "done", "late", "outstanding", "on_time_share"],
        [
            [
                month.month_start.isoformat()[:7],
                str(month.incidents),
                str(month.actions),
                str(month.done),
                str(month.late),
                str(month.outstanding),
                "" if month.on_time_share is None else f"{month.on_time_share:.3f}",
            ]
            for month in report.months
        ],
    )
