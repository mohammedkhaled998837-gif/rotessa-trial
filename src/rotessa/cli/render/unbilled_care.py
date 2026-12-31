"""Care nobody billed, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money, signed_hours
from rotessa.cli.render.collection import csv_text
from rotessa.domain.unbilled_care import UnbilledCare


def unbilled_care_text(report: UnbilledCare) -> str:
    """Each client, what was delivered, what was billed and what the gap is worth."""
    body = listing(
        report.rows,
        "Every delivered minute was billed.",
        ["Client", "Delivered", "Billed", "Unbilled", "Worth"],
        lambda row: [
            f"{row.client_name} ({row.client_reference})",
            signed_hours(row.delivered_minutes),
            signed_hours(row.billed_minutes),
            signed_hours(row.unbilled_minutes),
            money(row.unbilled_value_cents),
        ],
    )
    return (
        f"{body}\n  {signed_hours(report.unbilled_minutes)} hours "
        f"across {len(report.rows)} clients, "
        f"{money(report.unbilled_value_cents)} nobody billed"
    )


def unbilled_care_csv(report: UnbilledCare) -> str:
    """The same rows as a file, one client each."""
    return csv_text(
        [
            "client_reference",
            "client_name",
            "delivered_minutes",
            "billed_minutes",
            "unbilled_minutes",
            "unbilled_value_cents",
        ],
        [
            [
                row.client_reference,
                row.client_name,
                str(row.delivered_minutes),
                str(row.billed_minutes),
                str(row.unbilled_minutes),
                str(row.unbilled_value_cents),
            ]
            for row in report.rows
        ],
    )
