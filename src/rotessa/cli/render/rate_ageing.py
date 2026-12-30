"""How long each rate has stood, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.rate_ageing import RateAgeing


def rate_ageing_text(report: RateAgeing) -> str:
    """Each rate, the day it last moved, and the money it carried."""
    subject = "Contract" if report.side == "funder" else "Carer"
    body = listing(
        report.rows,
        f"No {report.side} rates on the books.",
        [subject, "Rate", "Changed", "Days", "In window"],
        lambda row: [
            row.reference,
            money(row.rate_cents),
            "never" if row.last_changed_on is None else row.last_changed_on.isoformat(),
            "-" if (days := row.days_since_change(as_of=report.as_of)) is None else str(days),
            money(row.money_in_window_cents),
        ],
    )
    oldest = report.oldest_days
    tail = (
        "No rate has a change date yet."
        if oldest is None
        else f"The longest standing rate has stood {oldest} days."
    )
    return f"{body}\n  {tail}"


def rate_ageing_csv(report: RateAgeing) -> str:
    """The same rows as a file, one rate each."""
    return csv_text(
        [
            "reference",
            "name",
            "rate_cents",
            "last_changed_on",
            "days_since_change",
            "money_in_window_cents",
        ],
        [
            [
                row.reference,
                row.name,
                str(row.rate_cents),
                "" if row.last_changed_on is None else row.last_changed_on.isoformat(),
                "" if (days := row.days_since_change(as_of=report.as_of)) is None else str(days),
                str(row.money_in_window_cents),
            ]
            for row in report.rows
        ],
    )
