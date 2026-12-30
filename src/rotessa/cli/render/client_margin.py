"""What each client makes, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.client_margin import ClientMarginReport


def client_margin_text(report: ClientMarginReport) -> str:
    """Each client's billing, the pay their care took and the margin between them."""
    body = listing(
        report.clients,
        "No billing or delivered care in the window.",
        ["Client", "Name", "Billed", "Pay", "Margin", "Margin share"],
        lambda row: [
            row.client_reference,
            row.client_name,
            money(row.billed_cents),
            money(row.pay_cents),
            money(row.margin_cents),
            f"{row.margin_bp / 100:.1f}%",
        ],
    )
    return (
        f"{body}\n  {money(report.billed_cents)} billed, {money(report.pay_cents)} of pay, "
        f"{money(report.margin_cents)} margin"
    )


def client_margin_csv(report: ClientMarginReport) -> str:
    """The same rows as a file, one client each."""
    return csv_text(
        ["client", "name", "billed_cents", "pay_cents", "margin_cents", "margin_bp"],
        [
            [
                row.client_reference,
                row.client_name,
                str(row.billed_cents),
                str(row.pay_cents),
                str(row.margin_cents),
                str(row.margin_bp),
            ]
            for row in report.clients
        ],
    )
