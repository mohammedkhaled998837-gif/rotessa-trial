"""How much of the team's absence one carer accounts for, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.absence_share import AbsenceShare


def absence_share_text(report: AbsenceShare) -> str:
    """Each carer's days lost and their share of the team's."""
    body = listing(
        report.carers,
        "No absence in the window.",
        ["Carer", "Name", "Days lost", "Share"],
        lambda row: [
            row.carer_reference,
            row.carer_name,
            str(row.days),
            f"{report.share_bp(row) / 100:.1f}%",
        ],
    )
    return f"{body}\n  {report.days} days lost across the team"


def absence_share_csv(report: AbsenceShare) -> str:
    """The same rows as a file, one carer each."""
    return csv_text(
        ["carer", "name", "days", "share_bp"],
        [
            [row.carer_reference, row.carer_name, str(row.days), str(report.share_bp(row))]
            for row in report.carers
        ],
    )
