"""How much medicine each client is on, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.medication_clients import MedicationClientReport


def medication_clients_text(report: MedicationClientReport) -> str:
    """Each client's medicines and the doses they add up to."""
    body = listing(
        report.clients,
        "No medicine prescribed in the window.",
        ["Client", "Name", "Medicines", "Doses", "Doses a day"],
        lambda row: [
            row.client_reference,
            row.client_name,
            str(row.medicines),
            str(row.doses),
            f"{row.doses_a_day_bp / 100:.2f}",
        ],
    )
    return f"{body}\n  {report.doses} doses across {report.clients_seen} clients"


def medication_clients_csv(report: MedicationClientReport) -> str:
    """The same rows as a file, one client each."""
    return csv_text(
        ["client", "name", "medicines", "doses", "days", "doses_a_day_bp"],
        [
            [
                row.client_reference,
                row.client_name,
                str(row.medicines),
                str(row.doses),
                str(row.days),
                str(row.doses_a_day_bp),
            ]
            for row in report.clients
        ],
    )
