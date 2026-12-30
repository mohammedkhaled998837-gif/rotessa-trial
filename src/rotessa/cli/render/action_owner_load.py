"""Open actions by owner, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.action_owner_load import ActionOwnerLoad


def action_owner_load_text(report: ActionOwnerLoad) -> str:
    """Every owner with something open, the most open first."""
    body = listing(
        report.rows,
        "Nobody is carrying an open action as of that day.",
        ["Owner", "Open", "Overdue", "Oldest late"],
        lambda row: [
            row.owner,
            str(row.open_actions),
            str(row.overdue),
            f"{row.oldest_days_late}d",
        ],
    )
    return (
        f"{body}\n  {report.open_actions} actions open across {report.owners} owners as of "
        f"{report.as_of.isoformat()}"
    )


def action_owner_load_csv(report: ActionOwnerLoad) -> str:
    """The same rows as a file."""
    return csv_text(
        ["owner", "open_actions", "overdue", "oldest_days_late"],
        [
            [
                row.owner,
                str(row.open_actions),
                str(row.overdue),
                str(row.oldest_days_late),
            ]
            for row in report.rows
        ],
    )
