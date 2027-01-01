"""Open actions by owner, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.action_owner_load import ActionOwnerLoad


def action_owner_load_table(report: ActionOwnerLoad) -> ReportTable:
    """Every owner with something open, the most open first."""
    return ReportTable(
        fields=["owner", "open_actions", "overdue", "oldest_days_late"],
        rows=[
            (
                row.owner,
                row.open_actions,
                row.overdue,
                row.oldest_days_late,
            )
            for row in report.rows
        ],
        headings=["Owner", "Open", "Overdue", "Oldest late"],
        empty="Nobody is carrying an open action as of that day.",
        total=(
            f"{report.open_actions} actions open across {report.owners} owners as of "
            f"{report.as_of.isoformat()}"
        ),
        display_rows=[
            [
                row.owner,
                str(row.open_actions),
                str(row.overdue),
                f"{row.oldest_days_late}d",
            ]
            for row in report.rows
        ],
    )
