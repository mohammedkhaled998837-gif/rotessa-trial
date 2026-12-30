"""The rate changes made in a window, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money, percent
from rotessa.cli.render.collection import csv_text
from rotessa.domain.rate_changes import RateChanges


def rate_changes_text(report: RateChanges) -> str:
    """Each change, the rate it replaced and what it moved."""
    subject = "Contract" if report.side == "funder" else "Carer"
    body = listing(
        report.rows,
        "No rate changed in the window.",
        [subject, "From", "Was", "Now", "Moved"],
        lambda row: [
            f"{row.name} ({row.reference})",
            row.effective_from.isoformat(),
            "-" if row.previous_cents is None else money(row.previous_cents),
            money(row.rate_cents),
            "-"
            if row.change_cents is None
            else f"{money(row.change_cents)} ({percent(row.change_bp or 0)})",
        ],
    )
    middle = report.median_change_bp
    return (
        f"{body}\n  {len(report.rises)} up and {len(report.cuts)} down, "
        f"a middle move of {'-' if middle is None else percent(middle)}"
    )


def rate_changes_csv(report: RateChanges) -> str:
    """The same rows as a file, one change each."""
    return csv_text(
        [
            "reference",
            "name",
            "effective_from",
            "previous_cents",
            "rate_cents",
            "change_cents",
            "change_bp",
        ],
        [
            [
                row.reference,
                row.name,
                row.effective_from.isoformat(),
                "" if row.previous_cents is None else str(row.previous_cents),
                str(row.rate_cents),
                "" if row.change_cents is None else str(row.change_cents),
                "" if row.change_bp is None else str(row.change_bp),
            ]
            for row in report.rows
        ],
    )
