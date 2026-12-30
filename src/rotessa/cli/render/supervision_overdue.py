"""Carers past their next supervision, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.supervision_overdue import SupervisionOverdue


def supervision_overdue_text(report: SupervisionOverdue) -> str:
    """Each carer past their next supervision, the longest wait first."""
    body = listing(
        report.rows,
        "No carer is past their next supervision as of that day.",
        ["Carer", "Last held", "Next was due", "Overdue"],
        lambda row: [
            row.carer_reference,
            row.last_held_on.isoformat(),
            row.next_due_on.isoformat(),
            f"{row.overdue_days}d",
        ],
    )
    return (
        f"{body}\n  {report.carers} carers are past their next supervision as of "
        f"{report.as_of.isoformat()}, the longest by {report.longest_days} days"
    )


def supervision_overdue_csv(report: SupervisionOverdue) -> str:
    """The same rows as a file."""
    return csv_text(
        ["carer_reference", "last_held_on", "next_due_on", "overdue_days"],
        [
            [
                row.carer_reference,
                row.last_held_on.isoformat(),
                row.next_due_on.isoformat(),
                str(row.overdue_days),
            ]
            for row in report.rows
        ],
    )
