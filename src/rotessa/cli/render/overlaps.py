"""Visits one carer is booked on twice, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.overlaps import Overlaps


def overlaps_text(report: Overlaps) -> str:
    """Each clash, the two visits in it and what the shared minutes cost."""
    body = listing(
        report.rows,
        "No carer is booked on two visits at once.",
        ["Carer", "Day", "First", "Second", "Minutes", "Pay"],
        lambda row: [
            f"{row.carer_name} ({row.carer_reference})",
            row.day.isoformat(),
            f"{row.first_client} {row.first_window}",
            f"{row.second_client} {row.second_window}",
            str(row.minutes),
            money(row.pay_cents),
        ],
    )
    return (
        f"{body}\n  {report.minutes} minutes double-booked over {len(report.rows)} pairs "
        f"across {report.carers} carers, {money(report.pay_cents)} of pay"
    )


def overlaps_csv(report: Overlaps) -> str:
    """The same rows as a file, one pair each."""
    return csv_text(
        [
            "carer_reference",
            "carer_name",
            "day",
            "first_client",
            "first_window",
            "second_client",
            "second_window",
            "minutes",
            "pay_cents",
        ],
        [
            [
                row.carer_reference,
                row.carer_name,
                row.day.isoformat(),
                row.first_client,
                row.first_window,
                row.second_client,
                row.second_window,
                str(row.minutes),
                str(row.pay_cents),
            ]
            for row in report.rows
        ],
    )
