"""Supervisions held while the carer was away, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.supervision_during_absence import SupervisionDuringAbsenceReport


def supervision_during_absence_table(report: SupervisionDuringAbsenceReport) -> ReportTable:
    """The earliest first."""
    return ReportTable(
        fields=[
            "supervision_id",
            "carer_reference",
            "held_on",
            "kind",
            "absence_start",
            "absence_end",
            "absence_kind",
        ],
        rows=[
            (
                row.supervision_id,
                row.carer_reference,
                row.held_on.isoformat(),
                row.kind,
                row.absence_start.isoformat(),
                row.absence_end.isoformat(),
                row.absence_kind,
            )
            for row in report.rows
        ],
        headings=["Carer", "Held", "Kind", "Away", "Reason"],
        empty="No supervision is recorded on a day the carer was away.",
        total=(
            f"{report.sessions} supervisions across {report.carers} carers are recorded on "
            "days the carer was away"
        ),
        display_rows=[
            [
                row.carer_reference,
                row.held_on.isoformat(),
                row.kind,
                f"{row.absence_start.isoformat()} to {row.absence_end.isoformat()}",
                row.absence_kind,
            ]
            for row in report.rows
        ],
    )
