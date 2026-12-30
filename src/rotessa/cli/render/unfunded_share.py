"""How much of the care given is beyond the cap, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.cli.render.collection import csv_text
from rotessa.domain.unfunded_share import UnfundedShare


def unfunded_share_text(report: UnfundedShare) -> str:
    """Each funder's unfunded minutes, the care delivered and the share."""
    body = listing(
        report.funders,
        "No care or unfunded minutes in the window.",
        ["Funder", "Unfunded", "Delivered", "Share"],
        lambda row: [
            row.funder_reference,
            str(row.unfunded_minutes),
            str(row.delivered_minutes),
            "-" if row.share_bp is None else f"{row.share_bp / 100:.1f}%",
        ],
    )
    return (
        f"{body}\n  {report.unfunded_minutes} minutes beyond the caps against "
        f"{report.delivered_minutes} delivered"
    )


def unfunded_share_csv(report: UnfundedShare) -> str:
    """The same rows as a file, one funder each."""
    return csv_text(
        ["funder", "unfunded_minutes", "delivered_minutes", "share_bp"],
        [
            [
                row.funder_reference,
                str(row.unfunded_minutes),
                str(row.delivered_minutes),
                "" if row.share_bp is None else str(row.share_bp),
            ]
            for row in report.funders
        ],
    )
