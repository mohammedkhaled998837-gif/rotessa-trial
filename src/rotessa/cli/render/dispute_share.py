"""How much of each funder's billing is in dispute, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.dispute_share import DisputeShare


def dispute_share_text(report: DisputeShare) -> str:
    """Each funder's open disputes, the billing behind them and the share."""
    body = listing(
        report.funders,
        "No disputes or billing in the window.",
        ["Funder", "Disputes", "Disputed", "Billed with tax", "Share"],
        lambda row: [
            row.funder_reference,
            str(row.disputes),
            money(row.disputed_cents),
            money(row.billed_cents),
            "-" if row.share_bp is None else f"{row.share_bp / 100:.1f}%",
        ],
    )
    return (
        f"{body}\n  {money(report.disputed_cents)} in dispute against "
        f"{money(report.billed_cents)} billed with tax"
    )


def dispute_share_csv(report: DisputeShare) -> str:
    """The same rows as a file, one funder each."""
    return csv_text(
        ["funder", "disputes", "disputed_cents", "billed_cents", "share_bp"],
        [
            [
                row.funder_reference,
                str(row.disputes),
                str(row.disputed_cents),
                str(row.billed_cents),
                "" if row.share_bp is None else str(row.share_bp),
            ]
            for row in report.funders
        ],
    )
