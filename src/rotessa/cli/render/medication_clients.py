"""How much medicine each client is on, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.medication_clients import MedicationClientReport


def medication_clients_table(report: MedicationClientReport) -> ReportTable:
    """Each client's medicines and the doses they add up to."""
    return ReportTable(
        fields=["client", "name", "medicines", "doses", "days", "doses_a_day_bp"],
        rows=[
            (
                row.client_reference,
                row.client_name,
                row.medicines,
                row.doses,
                row.days,
                row.doses_a_day_bp,
            )
            for row in report.clients
        ],
        headings=["Client", "Name", "Medicines", "Doses", "Doses a day"],
        empty="No medicine prescribed in the window.",
        total=(f"{report.doses} doses across {report.clients_seen} clients"),
        display_rows=[
            [
                row.client_reference,
                row.client_name,
                str(row.medicines),
                str(row.doses),
                f"{row.doses_a_day_bp / 100:.2f}",
            ]
            for row in report.clients
        ],
    )
