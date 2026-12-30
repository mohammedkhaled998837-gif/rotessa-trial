"""The medicine rounds, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.medication_rounds import RoundReport


def medication_rounds_text(report: RoundReport) -> str:
    """Each part of the day, from the night round to the evening."""
    body = listing(
        report.bands,
        "No medicine prescribed in the window.",
        ["Round", "Doses", "Clients", "Doses a day"],
        lambda band: [
            band.band,
            str(band.doses),
            str(band.clients),
            f"{band.doses_a_day_bp / 100:.2f}",
        ],
    )
    return f"{body}\n  {report.doses} doses due across {report.days} days"


def medication_rounds_csv(report: RoundReport) -> str:
    """The same rows as a file, one round each."""
    return csv_text(
        ["band", "doses", "clients", "days", "doses_a_day_bp"],
        [
            [
                band.band,
                str(band.doses),
                str(band.clients),
                str(band.days),
                str(band.doses_a_day_bp),
            ]
            for band in report.bands
        ],
    )
