"""The clients billed off their contract's rate, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.rate_drift import RateDrift


def _hours(minutes: int) -> str:
    """Minutes as hours and minutes, the way a rota is read."""
    return f"{minutes // 60}.{minutes % 60:02d}"


def rate_drift_text(report: RateDrift) -> str:
    """Each client's billed hour against the hour its contract pays."""
    body = listing(
        report.rows,
        "Every client was billed at its contract's rate.",
        ["Client", "Hours", "Billed", "Contract", "Drift"],
        lambda row: [
            f"{row.client_name} ({row.client_reference})",
            _hours(row.minutes),
            "-" if row.billed_per_hour_cents is None else money(row.billed_per_hour_cents),
            money(row.contract_rate_cents),
            "-" if row.drift_cents is None else money(row.drift_cents),
        ],
    )
    return (
        f"{body}\n  {len(report.under_charged)} clients billed under their contract, "
        f"{_hours(report.minutes)} hours off the agreed rate"
    )


def rate_drift_csv(report: RateDrift) -> str:
    """The same rows as a file, one client each."""
    return csv_text(
        [
            "client_reference",
            "client_name",
            "minutes",
            "billed_cents",
            "contract_rate_cents",
            "billed_per_hour_cents",
            "drift_cents",
        ],
        [
            [
                row.client_reference,
                row.client_name,
                str(row.minutes),
                str(row.billed_cents),
                str(row.contract_rate_cents),
                "" if row.billed_per_hour_cents is None else str(row.billed_per_hour_cents),
                "" if row.drift_cents is None else str(row.drift_cents),
            ]
            for row in report.rows
        ],
    )
