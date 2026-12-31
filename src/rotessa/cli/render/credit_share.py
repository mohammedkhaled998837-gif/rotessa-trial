"""How much of each funder's billing was corrected away, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.credit_share import CreditShare


def credit_share_text(report: CreditShare) -> str:
    """Each funder's credits, the billing behind them and the share."""
    body = listing(
        report.funders,
        "No credits or billing in the window.",
        ["Funder", "Notes", "Credited", "Billed with tax", "Share"],
        lambda row: [
            row.funder_reference,
            str(row.notes),
            money(row.credited_cents),
            money(row.billed_cents),
            "-" if row.share_bp is None else f"{row.share_bp / 100:.1f}%",
        ],
    )
    return (
        f"{body}\n  {money(report.credited_cents)} credited against "
        f"{money(report.billed_cents)} billed with tax"
    )


def credit_share_csv(report: CreditShare) -> str:
    """The same rows as a file, one funder each."""
    return csv_text(
        ["funder", "notes", "credited_cents", "billed_cents", "share_bp"],
        [
            [
                row.funder_reference,
                str(row.notes),
                str(row.credited_cents),
                str(row.billed_cents),
                "" if row.share_bp is None else str(row.share_bp),
            ]
            for row in report.funders
        ],
    )
