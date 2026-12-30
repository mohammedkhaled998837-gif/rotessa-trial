"""What each client brought in, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.client_billing import ClientBillingReport


def client_billing_text(report: ClientBillingReport) -> str:
    """Each client's billed hours, the money and the hour it came to."""
    body = listing(
        report.clients,
        "No invoice was issued in the window.",
        ["Client", "Hours", "Billed", "An hour"],
        lambda row: [
            row.client_reference,
            f"{row.minutes // 60}.{row.minutes % 60:02d}",
            money(row.amount_cents),
            money(row.rate_cents),
        ],
    )
    hours = f"{report.minutes // 60}h {report.minutes % 60:02d}m"
    return f"{body}\n  {hours} billed for {money(report.amount_cents)}"


def client_billing_csv(report: ClientBillingReport) -> str:
    """The same rows as a file, one client each."""
    return csv_text(
        ["client", "lines", "minutes", "amount_cents", "rate_cents"],
        [
            [
                row.client_reference,
                str(row.lines),
                str(row.minutes),
                str(row.amount_cents),
                str(row.rate_cents),
            ]
            for row in report.clients
        ],
    )
