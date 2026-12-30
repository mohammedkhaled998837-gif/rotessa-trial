"""How much of the billing one client carries, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money, percent
from rotessa.cli.render.collection import csv_text
from rotessa.domain.client_concentration import ClientConcentration

#: The share a reader is usually asking about when they ask how concentrated a book is.
HALF = 5_000


def client_concentration_text(report: ClientConcentration) -> str:
    """Each client's billing and its share, and how few make up half the book."""
    body = listing(
        report.rows,
        "Nothing was billed in the window.",
        ["Client", "Billed", "Share"],
        lambda row: [
            row.client_reference,
            money(row.billed_cents),
            percent(row.share_bp(total_cents=report.billed_cents)),
        ],
    )
    half = report.carrying(share_bp=HALF)
    return (
        f"{body}\n  {len(half)} of {len(report.rows)} clients carry half the billing; "
        f"the biggest is {percent(report.top_share_bp)}"
    )


def client_concentration_csv(report: ClientConcentration) -> str:
    """The same rows as a file, one client each."""
    return csv_text(
        ["client_reference", "billed_cents", "minutes", "share_bp"],
        [
            [
                row.client_reference,
                str(row.billed_cents),
                str(row.minutes),
                str(row.share_bp(total_cents=report.billed_cents)),
            ]
            for row in report.rows
        ],
    )
