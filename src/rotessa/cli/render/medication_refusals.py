"""Which clients refuse their medicine, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, percent
from rotessa.cli.render.collection import csv_text
from rotessa.domain.medication_refusals import MedicationRefusals


def medication_refusals_text(report: MedicationRefusals) -> str:
    """Each client, the doses recorded and the ones refused."""
    body = listing(
        report.rows,
        "No dose was refused in the window.",
        ["Client", "Doses", "Refused", "Share", "Withheld"],
        lambda row: [
            f"{row.client_name} ({row.client_reference})",
            str(row.doses),
            str(row.refused),
            percent(row.refused_bp),
            str(row.withheld),
        ],
    )
    return (
        f"{body}\n  {report.refused} refusals across {len(report.rows)} clients, "
        f"out of {report.doses} recorded doses"
    )


def medication_refusals_csv(report: MedicationRefusals) -> str:
    """The same rows as a file, one client each."""
    return csv_text(
        ["client_reference", "client_name", "doses", "refused", "withheld", "refused_bp"],
        [
            [
                row.client_reference,
                row.client_name,
                str(row.doses),
                str(row.refused),
                str(row.withheld),
                str(row.refused_bp),
            ]
            for row in report.rows
        ],
    )
