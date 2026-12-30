"""The debt ledger, as a table and as a file."""

from __future__ import annotations

from collections.abc import Sequence

from rotessa.cli.render import money, table
from rotessa.cli.render.billing import decimal_cents
from rotessa.cli.render.collection import csv_text
from rotessa.domain.debt_movement import DebtMonth

_COLUMNS = (
    "Opening",
    "Invoiced",
    "Credited",
    "Received",
    "Refunded",
    "Written off",
    "Closing",
)


def _amounts(month: DebtMonth) -> list[int]:
    return [
        month.opening_cents,
        month.invoiced_cents,
        month.credited_cents,
        month.received_cents,
        month.refunded_cents,
        month.written_off_cents,
        month.closing_cents,
    ]


def debt_movement_text(months: Sequence[DebtMonth]) -> str:
    """The ledger with a closing line, because the last figure is the one asked for."""
    body = table(
        ["Month", *_COLUMNS],
        [
            [month.month_start.strftime("%Y-%m"), *[money(value) for value in _amounts(month)]]
            for month in months
        ],
    )
    if not months:
        return body
    return f"{body}\n\nClosing balance: {money(months[-1].closing_cents)}"


def debt_movement_csv(months: Sequence[DebtMonth]) -> str:
    """The same rows as a file, money as a plain decimal, the header always first."""
    return csv_text(
        [
            "month",
            "opening",
            "invoiced",
            "credited",
            "received",
            "refunded",
            "written_off",
            "closing",
        ],
        [
            [
                month.month_start.isoformat()[:7],
                *[decimal_cents(value) for value in _amounts(month)],
            ]
            for month in months
        ],
    )
