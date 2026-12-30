"""How much of each funder's billing is held back, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.retention_share import RetentionShare


def retention_share_text(report: RetentionShare) -> str:
    """Each funder's held-back money, the billing behind it and the share."""
    body = listing(
        report.funders,
        "No retention or billing in the window.",
        ["Funder", "Retained", "Billed", "Share"],
        lambda row: [
            row.funder_reference,
            money(row.retained_cents),
            money(row.billed_cents),
            "-" if row.share_bp is None else f"{row.share_bp / 100:.1f}%",
        ],
    )
    return (
        f"{body}\n  {money(report.retained_cents)} held back against "
        f"{money(report.billed_cents)} billed"
    )


def retention_share_csv(report: RetentionShare) -> str:
    """The same rows as a file, one funder each."""
    return csv_text(
        ["funder", "retained_cents", "billed_cents", "share_bp"],
        [
            [
                row.funder_reference,
                str(row.retained_cents),
                str(row.billed_cents),
                "" if row.share_bp is None else str(row.share_bp),
            ]
            for row in report.funders
        ],
    )
