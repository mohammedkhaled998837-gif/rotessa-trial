"""The pay run split between employed staff and bank, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.pay_mix import PayMix


def pay_mix_text(mix: PayMix) -> str:
    """Each month's pay, split between the two kinds of staff."""
    body = listing(
        mix.months,
        "No pay in the window.",
        ["Month", "Employed", "Bank", "Bank share"],
        lambda month: [
            month.month_start.isoformat()[:7],
            money(month.employed_cents),
            money(month.bank_cents),
            f"{month.bank_share_bp / 100:.1f}%",
        ],
    )
    total = money(mix.employed_cents + mix.bank_cents)
    return f"{body}\n  {total} of pay, {mix.bank_share_bp / 100:.1f}% of it to bank carers"


def pay_mix_csv(mix: PayMix) -> str:
    """The same rows as a file, one month each."""
    return csv_text(
        [
            "month",
            "employed_cents",
            "bank_cents",
            "employed_minutes",
            "bank_minutes",
            "bank_share_bp",
        ],
        [
            [
                month.month_start.isoformat()[:7],
                str(month.employed_cents),
                str(month.bank_cents),
                str(month.employed_minutes),
                str(month.bank_minutes),
                str(month.bank_share_bp),
            ]
            for month in mix.months
        ],
    )
