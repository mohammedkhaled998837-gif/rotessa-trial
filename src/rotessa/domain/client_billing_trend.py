"""
What each client was billed, month by month. The client billing report gives one window as a
single figure per client. A window is the wrong shape for a client whose care is growing or
shrinking: two clients can bill the same over a quarter with one of them climbing and the
other falling away. The months are the months the invoices were issued in, which is when the
funder was asked, and the client is the reference the line prints. A client with no billing
in a month has no row for it rather than a zero, because the question is when the money
came, not how many months it did not.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import billing_reports
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class ClientMonth:
    """One client's billing in one month."""

    client_reference: str
    month_start: date
    minutes: int
    billed_cents: int


@dataclass(frozen=True, slots=True)
class ClientBillingTrend:
    """Every billed client and month, a client's months read together."""

    rows: tuple[ClientMonth, ...]

    @property
    def billed_cents(self) -> int:
        return sum(row.billed_cents for row in self.rows)

    @property
    def clients(self) -> int:
        return len({row.client_reference for row in self.rows})


def client_billing_trend(database: Database, *, start: date, end: date) -> ClientBillingTrend:
    """What each client was billed in each month of the window."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    rows = [
        ClientMonth(
            client_reference=client,
            month_start=month,
            minutes=minutes,
            billed_cents=amount,
        )
        for month, client, minutes, amount in billing_reports.billed_lines_by_client_month(
            database, start=start, end=end
        )
    ]
    return ClientBillingTrend(
        rows=tuple(sorted(rows, key=lambda row: (row.client_reference, row.month_start)))
    )
