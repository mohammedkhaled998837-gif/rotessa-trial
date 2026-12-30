"""What the bank hours cost over the employed ones, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.collection import csv_text
from rotessa.domain.bank_premium import BankPremium


def _hours(minutes: int) -> str:
    """Minutes as hours and minutes, the way a rota is read."""
    return f"{minutes // 60}.{minutes % 60:02d}"


def bank_premium_text(report: BankPremium) -> str:
    """Each month's hour on each side, and the premium between them."""
    body = listing(
        report.months,
        "No pay in the window.",
        ["Month", "Employed", "Bank", "Premium", "Paid over"],
        lambda row: [
            row.month_start.isoformat()[:7],
            "-" if row.employed_per_hour_cents is None else money(row.employed_per_hour_cents),
            "-" if row.bank_per_hour_cents is None else money(row.bank_per_hour_cents),
            "-" if row.premium_cents is None else money(row.premium_cents),
            money(row.premium_paid_cents),
        ],
    )
    return (
        f"{body}\n  {money(report.premium_paid_cents)} paid over the employed hour "
        "across the window"
    )


def bank_premium_csv(report: BankPremium) -> str:
    """The same rows as a file, one month each."""
    return csv_text(
        [
            "month",
            "employed_cents",
            "employed_minutes",
            "bank_cents",
            "bank_minutes",
            "employed_per_hour_cents",
            "bank_per_hour_cents",
            "premium_cents",
            "premium_paid_cents",
        ],
        [
            [
                row.month_start.isoformat()[:7],
                str(row.employed_cents),
                str(row.employed_minutes),
                str(row.bank_cents),
                str(row.bank_minutes),
                "" if row.employed_per_hour_cents is None else str(row.employed_per_hour_cents),
                "" if row.bank_per_hour_cents is None else str(row.bank_per_hour_cents),
                "" if row.premium_cents is None else str(row.premium_cents),
                str(row.premium_paid_cents),
            ]
            for row in report.months
        ],
    )
