"""The medicine rounds, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.medication_rounds import RoundReport


def medication_rounds_table(report: RoundReport) -> ReportTable:
    """Each part of the day, from the night round to the evening."""
    return ReportTable(
        fields=["band", "doses", "clients", "days", "doses_a_day_bp"],
        rows=[
            (
                band.band,
                band.doses,
                band.clients,
                band.days,
                band.doses_a_day_bp,
            )
            for band in report.bands
        ],
        headings=["Round", "Doses", "Clients", "Doses a day"],
        empty="No medicine prescribed in the window.",
        total=(f"{report.doses} doses due across {report.days} days"),
        display_rows=[
            [
                band.band,
                str(band.doses),
                str(band.clients),
                f"{band.doses_a_day_bp / 100:.2f}",
            ]
            for band in report.bands
        ],
    )
