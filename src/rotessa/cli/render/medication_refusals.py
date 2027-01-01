"""Which clients refuse their medicine, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import percent
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.medication_refusals import MedicationRefusals


def medication_refusals_table(report: MedicationRefusals) -> ReportTable:
    """Each client, the doses recorded and the ones refused."""
    return ReportTable(
        fields=["client_reference", "client_name", "doses", "refused", "withheld", "refused_bp"],
        rows=[
            (
                row.client_reference,
                row.client_name,
                row.doses,
                row.refused,
                row.withheld,
                row.refused_bp,
            )
            for row in report.rows
        ],
        headings=["Client", "Doses", "Refused", "Share", "Withheld"],
        empty="No dose was refused in the window.",
        total=(
            f"{report.refused} refusals across {len(report.rows)} clients, "
            f"out of {report.doses} recorded doses"
        ),
        display_rows=[
            [
                f"{row.client_name} ({row.client_reference})",
                str(row.doses),
                str(row.refused),
                percent(row.refused_bp),
                str(row.withheld),
            ]
            for row in report.rows
        ],
    )
