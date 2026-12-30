"""What an hour of a client's care leaves, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.client_hour_margin import ClientHourMargin


def _hours(minutes: int) -> str:
    """Minutes as hours and minutes, the way a rota is read."""
    return f"{minutes // 60}.{minutes % 60:02d}"


def client_hour_margin_text(report: ClientHourMargin) -> str:
    """Each client's hours, the money on them and what an hour left."""
    body = listing(
        report.rows,
        "No client had care delivered in the window.",
        ["Client", "Hours", "Earned", "Pay", "An hour"],
        lambda row: [
            f"{row.client_name} ({row.client_reference})",
            _hours(row.delivered_minutes),
            money(row.billed_cents),
            money(row.pay_cents),
            "-" if row.margin_per_hour_cents is None else money(row.margin_per_hour_cents),
        ],
    )
    return (
        f"{body}\n  {_hours(report.delivered_minutes)} hours across the clients, "
        f"{money(report.margin_cents)} left over the pay"
    )


def client_hour_margin_csv(report: ClientHourMargin) -> str:
    """The same rows as a file, one client each."""
    return csv_text(
        [
            "client_reference",
            "client_name",
            "delivered_minutes",
            "billed_cents",
            "pay_cents",
            "margin_cents",
            "margin_per_hour_cents",
        ],
        [
            [
                row.client_reference,
                row.client_name,
                str(row.delivered_minutes),
                str(row.billed_cents),
                str(row.pay_cents),
                str(row.margin_cents),
                "" if row.margin_per_hour_cents is None else str(row.margin_per_hour_cents),
            ]
            for row in report.rows
        ],
    )
