"""How the money arrives, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.payment_methods import MethodMix


def payment_methods_text(mix: MethodMix) -> str:
    """Each way of paying, the payments that used it and its share of the receipts."""
    body = listing(
        mix.methods,
        "No payment received in the window.",
        ["Method", "Payments", "Amount", "Share"],
        lambda row: [
            row.method,
            str(row.payments),
            money(row.amount_cents),
            f"{mix.share_bp(row) / 100:.1f}%",
        ],
    )
    return f"{body}\n  {mix.payments} payments, {money(mix.amount_cents)} received"


def payment_methods_csv(mix: MethodMix) -> str:
    """The same rows as a file, one method each."""
    return csv_text(
        ["method", "payments", "amount_cents", "share_bp"],
        [
            [row.method, str(row.payments), str(row.amount_cents), str(mix.share_bp(row))]
            for row in mix.methods
        ],
    )
