"""Collection by funder, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.funder_collection import FunderCollectionReport


def funder_collection_text(report: FunderCollectionReport) -> str:
    """Each funder's billing, the money back and the share it came to."""
    body = listing(
        report.funders,
        "No billing or receipts in the window.",
        ["Funder", "Issued", "Collected", "Share"],
        lambda row: [
            row.funder_reference,
            money(row.issued_cents),
            money(row.collected_cents),
            f"{row.share_bp / 100:.1f}%",
        ],
    )
    return (
        f"{body}\n  {money(report.collected_cents)} collected against "
        f"{money(report.issued_cents)} issued"
    )


def funder_collection_csv(report: FunderCollectionReport) -> str:
    """The same rows as a file, one funder each."""
    return csv_text(
        ["funder", "issued_cents", "collected_cents", "share_bp"],
        [
            [
                row.funder_reference,
                str(row.issued_cents),
                str(row.collected_cents),
                str(row.share_bp),
            ]
            for row in report.funders
        ],
    )
