"""Carers supervised twice on one day, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.supervision_same_day import SupervisionSameDayReport


def supervision_same_day_text(report: SupervisionSameDayReport) -> str:
    """The earliest first."""
    body = listing(
        report.rows,
        "No carer is supervised twice on one day.",
        ["Carer", "Day", "Sessions", "Kinds", "Supervisors"],
        lambda row: [
            row.carer_reference,
            row.held_on.isoformat(),
            str(row.sessions),
            row.kinds,
            row.supervisors,
        ],
    )
    return (
        f"{body}\n  {report.days} carer-days carry more than one supervision, "
        f"{report.extra_sessions} sessions more than there should be, across {report.carers} carers"
    )


def supervision_same_day_csv(report: SupervisionSameDayReport) -> str:
    """The same rows as a file."""
    return csv_text(
        ["carer_reference", "held_on", "sessions", "kinds", "supervisors"],
        [
            [
                row.carer_reference,
                row.held_on.isoformat(),
                str(row.sessions),
                row.kinds,
                row.supervisors,
            ]
            for row in report.rows
        ],
    )
