"""Care nobody billed, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import money, signed_hours
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.unbilled_care import UnbilledCare


def unbilled_care_table(report: UnbilledCare) -> ReportTable:
    """Each client, what was delivered, what was billed and what the gap is worth."""
    return ReportTable(
        fields=[
            "client_reference",
            "client_name",
            "delivered_minutes",
            "billed_minutes",
            "unbilled_minutes",
            "unbilled_value_cents",
        ],
        rows=[
            (
                row.client_reference,
                row.client_name,
                row.delivered_minutes,
                row.billed_minutes,
                row.unbilled_minutes,
                row.unbilled_value_cents,
            )
            for row in report.rows
        ],
        headings=["Client", "Delivered", "Billed", "Unbilled", "Worth"],
        empty="Every delivered minute was billed.",
        total=(
            f"{signed_hours(report.unbilled_minutes)} hours "
            f"across {len(report.rows)} clients, "
            f"{money(report.unbilled_value_cents)} nobody billed"
        ),
        display_rows=[
            [
                f"{row.client_name} ({row.client_reference})",
                signed_hours(row.delivered_minutes),
                signed_hours(row.billed_minutes),
                signed_hours(row.unbilled_minutes),
                money(row.unbilled_value_cents),
            ]
            for row in report.rows
        ],
    )
