"""Supervisions held while the carer was away, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.supervision_during_absence import SupervisionDuringAbsenceReport


def supervision_during_absence_text(report: SupervisionDuringAbsenceReport) -> str:
    """The earliest first."""
    body = listing(
        report.rows,
        "No supervision is recorded on a day the carer was away.",
        ["Carer", "Held", "Kind", "Away", "Reason"],
        lambda row: [
            row.carer_reference,
            row.held_on.isoformat(),
            row.kind,
            f"{row.absence_start.isoformat()} to {row.absence_end.isoformat()}",
            row.absence_kind,
        ],
    )
    return (
        f"{body}\n  {report.sessions} supervisions across {report.carers} carers are recorded on "
        "days the carer was away"
    )


def supervision_during_absence_csv(report: SupervisionDuringAbsenceReport) -> str:
    """The same rows as a file."""
    return csv_text(
        [
            "supervision_id",
            "carer_reference",
            "held_on",
            "kind",
            "absence_start",
            "absence_end",
            "absence_kind",
        ],
        [
            [
                row.supervision_id,
                row.carer_reference,
                row.held_on.isoformat(),
                row.kind,
                row.absence_start.isoformat(),
                row.absence_end.isoformat(),
                row.absence_kind,
            ]
            for row in report.rows
        ],
    )
