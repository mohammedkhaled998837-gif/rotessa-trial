"""What happened to the doses that were due, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, percent
from rotessa.cli.render.collection import csv_text
from rotessa.domain.medication_outcomes import MedicationOutcomes


def medication_outcomes_text(report: MedicationOutcomes) -> str:
    """Each outcome, the doses it covers and its share."""
    body = listing(
        report.rows,
        "No doses were recorded in the window.",
        ["Outcome", "Doses", "Share"],
        lambda row: [
            row.outcome,
            str(row.doses),
            percent(row.share_bp(total=report.doses)),
        ],
    )
    return f"{body}\n  {report.doses} doses recorded in the window"


def medication_outcomes_csv(report: MedicationOutcomes) -> str:
    """The same rows as a file, one outcome each."""
    return csv_text(
        ["outcome", "doses", "share_bp"],
        [
            [row.outcome, str(row.doses), str(row.share_bp(total=report.doses))]
            for row in report.rows
        ],
    )
