"""The disputes a period settled, as a table and as a file."""

from __future__ import annotations

from collections.abc import Sequence

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.billing import decimal_cents
from rotessa.cli.render.collection import csv_text
from rotessa.domain.dispute_outcomes import (
    DisputeOutcome,
    FunderOutcome,
    SettledDispute,
)


def _percent(basis_points: int) -> str:
    return f"{basis_points / 100:.1f}%"


def settled_text(rows: Sequence[SettledDispute], outcome: DisputeOutcome) -> str:
    """Each argument that ended, and what the period's arguments came to."""
    body = listing(
        rows,
        "No disputes were settled in the window.",
        ["Invoice", "Funder", "Amount", "Opened", "Settled", "Days", "Outcome"],
        lambda row: [
            row.invoice_number,
            row.funder_reference,
            money(row.amount_cents),
            row.opened_on.isoformat(),
            row.resolved_on.isoformat(),
            str(row.days_open),
            row.outcome,
        ],
    )
    argued = outcome.accepted_cents + outcome.rejected_cents
    summary = (
        f"  conceded {money(outcome.accepted_cents)} of {money(argued)} argued "
        f"({_percent(outcome.conceded_bp)})\n"
        f"  {outcome.settled_count} settled, {outcome.average_days_open} days open on average"
    )
    return f"{body}\n{summary}"


def settled_csv(rows: Sequence[SettledDispute]) -> str:
    """The same rows as a file, one argument each."""
    return csv_text(
        ["invoice", "funder", "amount", "opened", "settled", "days", "outcome", "reason"],
        [
            [
                row.invoice_number,
                row.funder_reference,
                decimal_cents(row.amount_cents),
                row.opened_on.isoformat(),
                row.resolved_on.isoformat(),
                str(row.days_open),
                row.outcome,
                row.reason,
            ]
            for row in rows
        ],
    )


def by_funder_text(rows: Sequence[FunderOutcome], total: int) -> str:
    """The same settlements per funder, with the money argued underneath."""
    body = listing(
        rows,
        "No disputes were settled in the window.",
        ["Funder", "Conceded", "Held", "Settled", "Average days"],
        lambda row: [
            row.funder_reference,
            money(row.accepted_cents),
            money(row.rejected_cents),
            str(row.settled_count),
            str(row.average_days_open),
        ],
    )
    return f"{body}\n  argued {money(total)}"


def by_funder_csv(rows: Sequence[FunderOutcome]) -> str:
    """The same rows as a file, one funder each."""
    return csv_text(
        ["funder", "conceded", "held", "settled", "average_days"],
        [
            [
                row.funder_reference,
                decimal_cents(row.accepted_cents),
                decimal_cents(row.rejected_cents),
                str(row.settled_count),
                str(row.average_days_open),
            ]
            for row in rows
        ],
    )
