"""Carers past an appraisal, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.appraisal_lapsed import AppraisalLapsed


def appraisal_lapsed_text(report: AppraisalLapsed) -> str:
    """Every carer past an appraisal, the longest overdue first."""
    body = listing(
        report.rows,
        "Every active carer is inside their appraisal.",
        ["Carer", "Last appraisal", "Was due", "Overdue"],
        lambda row: [
            row.carer_reference,
            "-" if row.last_held_on is None else row.last_held_on.isoformat(),
            "-" if row.next_due_on is None else row.next_due_on.isoformat(),
            "-" if row.never else f"{row.days_over}d",
        ],
    )
    return (
        f"{body}\n  {report.carers} carers are past an appraisal as of "
        f"{report.as_of.isoformat()}, {report.never_appraised} never appraised"
    )


def appraisal_lapsed_csv(report: AppraisalLapsed) -> str:
    """The same rows as a file."""
    return csv_text(
        ["carer_reference", "last_held_on", "next_due_on", "days_over"],
        [
            [
                row.carer_reference,
                "" if row.last_held_on is None else row.last_held_on.isoformat(),
                "" if row.next_due_on is None else row.next_due_on.isoformat(),
                "" if row.never else str(row.days_over),
            ]
            for row in report.rows
        ],
    )
