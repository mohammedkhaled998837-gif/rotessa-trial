"""What each contract makes, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.funder_margin import FunderMarginReport


def funder_margin_text(report: FunderMarginReport) -> str:
    """Each funder's billing, the pay it took and the margin between them."""
    body = listing(
        report.funders,
        "No billing or delivered care in the window.",
        ["Funder", "Billed", "Pay", "Margin", "Margin share"],
        lambda row: [
            row.funder_reference,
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


def funder_margin_csv(report: FunderMarginReport) -> str:
    """The same rows as a file, one funder each."""
    return csv_text(
        ["funder", "billed_cents", "pay_cents", "margin_cents", "margin_bp"],
        [
            [
                row.funder_reference,
                str(row.billed_cents),
                str(row.pay_cents),
                str(row.margin_cents),
                str(row.margin_bp),
            ]
            for row in report.funders
        ],
    )
