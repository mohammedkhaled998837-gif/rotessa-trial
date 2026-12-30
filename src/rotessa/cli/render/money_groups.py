"""The grouped money reports: one reason per line, biggest first."""

from __future__ import annotations

from collections.abc import Sequence

from rotessa.cli.render.base import listing, money
from rotessa.cli.render.billing import decimal_cents
from rotessa.cli.render.collection import csv_text
from rotessa.domain.money_groups import (
    ClientMinutes,
    FunderTotal,
    MonthDays,
    ReasonTotal,
)


def reason_totals_text(rows: Sequence[ReasonTotal], what: str) -> str:
    """The reasons with what each came to, and the total underneath."""
    body = listing(
        rows,
        f"No money was {what} in that period.",
        ["Reason", "Lines", "Amount"],
        lambda row: [row.reason, str(row.lines), money(row.amount_cents)],
    )
    return f"{body}\n  {what} {money(sum(row.amount_cents for row in rows))}"


def reason_totals_csv(rows: Sequence[ReasonTotal]) -> str:
    """The same rows as a file, one reason per line."""
    return csv_text(
        ["reason", "lines", "amount"],
        [[row.reason, str(row.lines), decimal_cents(row.amount_cents)] for row in rows],
    )


def funder_totals_text(rows: Sequence[FunderTotal], what: str) -> str:
    """One funder per line with the invoices behind the figure."""
    body = listing(
        rows,
        f"Nothing is {what}.",
        ["Funder", "Invoices", "Amount"],
        lambda row: [row.funder_reference, str(row.lines), money(row.amount_cents)],
    )
    return f"{body}\n  {what} {money(sum(row.amount_cents for row in rows))}"


def funder_totals_csv(rows: Sequence[FunderTotal]) -> str:
    """The same rows as a file, one funder per line."""
    return csv_text(
        ["funder", "invoices", "amount"],
        [[row.funder_reference, str(row.lines), decimal_cents(row.amount_cents)] for row in rows],
    )


def month_days_text(rows: Sequence[MonthDays]) -> str:
    """Days to pay by issue month, with the worst invoice beside the average."""
    return listing(
        rows,
        "No invoice was settled in that period.",
        ["Month", "Invoices", "Average", "Slowest"],
        lambda row: [
            row.month_start.isoformat()[:7],
            str(row.invoices),
            f"{row.average_days}d",
            f"{row.slowest_days}d",
        ],
    )


def month_days_csv(rows: Sequence[MonthDays]) -> str:
    """The same rows as a file, one month per line."""
    return csv_text(
        ["month", "invoices", "average_days", "slowest_days"],
        [
            [
                row.month_start.isoformat()[:7],
                str(row.invoices),
                str(row.average_days),
                str(row.slowest_days),
            ]
            for row in rows
        ],
    )


def client_minutes_text(rows: Sequence[ClientMinutes], minutes: int) -> str:
    """The care given beyond the cap, one client per line, biggest first."""
    body = listing(
        rows,
        "No care went beyond a funder's cap in that period.",
        ["Client", "Invoices", "Minutes"],
        lambda row: [row.client_reference, str(row.invoices), str(row.minutes)],
    )
    return f"{body}\n  unfunded {minutes} minutes"


def client_minutes_csv(rows: Sequence[ClientMinutes]) -> str:
    """The same rows as a file, one client per line."""
    return csv_text(
        ["client", "invoices", "minutes"],
        [[row.client_reference, str(row.invoices), str(row.minutes)] for row in rows],
    )
