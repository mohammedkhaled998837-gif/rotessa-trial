"""One invoice's history, as a table and as a file."""

from __future__ import annotations

from collections.abc import Sequence

from rotessa.cli.render import money, table
from rotessa.cli.render.billing import decimal_cents
from rotessa.cli.render.collection import csv_text
from rotessa.domain.invoice_history import HistoryLine


def history_text(number: str, lines: Sequence[HistoryLine]) -> str:
    """The movements with the balance after each, which is what the question asks."""
    if not lines:
        return f"{number} has no history yet: it has not been issued."
    body = table(
        ["On", "What", "Amount", "Balance"],
        [
            [
                line.on.isoformat(),
                line.description,
                money(line.amount_cents),
                money(line.balance_cents),
            ]
            for line in lines
        ],
    )
    return f"{body}\n\nBalance now: {money(lines[-1].balance_cents)}"


def history_csv(lines: Sequence[HistoryLine]) -> str:
    """The same rows as a file, money as a plain decimal, signed where it moves."""
    return csv_text(
        ["on", "kind", "description", "amount", "balance"],
        [
            [
                line.on.isoformat(),
                line.kind,
                line.description,
                decimal_cents(line.amount_cents),
                decimal_cents(line.balance_cents),
            ]
            for line in lines
        ],
    )
