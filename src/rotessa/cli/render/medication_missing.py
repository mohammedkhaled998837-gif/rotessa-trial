"""Doses with no record, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.medication_missing import MedicationMissing


def _share(value: float | None) -> str:
    """A share of the client's expected doses, or a dash when none were due."""
    return "-" if value is None else f"{value:.0%}"


def medication_missing_text(report: MedicationMissing) -> str:
    """Every client with a dose unrecorded, the most missing first."""
    body = listing(
        report.rows,
        "Every dose due in the window was recorded.",
        ["Client", "Due", "Recorded", "Missing", "Share"],
        lambda row: [
            row.client_reference,
            str(row.expected),
            str(row.recorded),
            str(row.missing),
            _share(row.share),
        ],
    )
    return f"{body}\n  {report.missing} doses had no record across {report.clients} clients"


def medication_missing_csv(report: MedicationMissing) -> str:
    """The same rows as a file."""
    return csv_text(
        ["client_reference", "expected", "recorded", "missing", "share"],
        [
            [
                row.client_reference,
                str(row.expected),
                str(row.recorded),
                str(row.missing),
                "" if row.share is None else f"{row.share:.3f}",
            ]
            for row in report.rows
        ],
    )
