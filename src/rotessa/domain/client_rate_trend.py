"""What each client was billed an hour, month by month.

The rate drift report compares the billed hour with the contract's hour in one window and the funder
rate trend shows what a contract's hour was worth. Neither shows a client whose billed hour has been
slipping: a rate that was not carried over, or a line typed at last year's figure, is a small loss a
month and a pattern over a year.

slipping: a rate not carried over, or a line typed at last year's figure, is a small loss a
what was agreed, and a month with no minutes billed has no hour to read.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import billing_reports
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class ClientRateMonth:
    """One client's billed hour in one month."""

    client_reference: str
    month_start: date
    minutes: int
    billed_cents: int

    @property
    def rate_cents(self) -> int | None:
        """What the client was billed an hour, or None when no minutes were billed."""
        if self.minutes <= 0:
            return None
        return (self.billed_cents * 60) // self.minutes


@dataclass(frozen=True, slots=True)
class ClientRateTrend:
    """Every client and month billed, a client's months read together."""

    rows: tuple[ClientRateMonth, ...]

    @property
    def clients(self) -> int:
        return len({row.client_reference for row in self.rows})


def client_rate_trend(database: Database, *, start: date, end: date) -> ClientRateTrend:
    """What each client was billed an hour in each month of the window."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    rows = [
        ClientRateMonth(
            client_reference=client, month_start=month, minutes=minutes, billed_cents=amount
        )
        for month, client, minutes, amount in billing_reports.billed_lines_by_client_month(
            database, start=start, end=end
        )
    ]
    return ClientRateTrend(
        rows=tuple(sorted(rows, key=lambda row: (row.client_reference, row.month_start)))
    )
