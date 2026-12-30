"""What each client was actually billed an hour, against what the contract pays.

A rate is agreed per contract and stored with the day it starts. The invoice lines carry the rate
they were built with, which is a copy of it: a line built before a rate change keeps the old
figure, and a line typed by hand can carry any figure at all. Neither shows up in a total, because
a total adds up whatever it was given.

This reads the two side by side, client by client, and shows only the ones that disagree. A client
billed under its contract's rate is money the agency gave away a line at a time.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import billing_reports
from rotessa.store import parties as party_store
from rotessa.store import rates as rate_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class BilledRate:
    """One client's billed hour against the hour its contract pays."""

    client_reference: str
    client_name: str
    minutes: int
    billed_cents: int
    contract_rate_cents: int

    @property
    def billed_per_hour_cents(self) -> int | None:
        """What the client was billed an hour, or None when no minutes were billed."""
        if self.minutes <= 0:
            return None
        return (self.billed_cents * 60) // self.minutes

    @property
    def drift_cents(self) -> int | None:
        """The billed hour less the contract's hour, which is negative when under-charged."""
        billed = self.billed_per_hour_cents
        if billed is None:
            return None
        return billed - self.contract_rate_cents


@dataclass(frozen=True, slots=True)
class RateDrift:
    """Every client billed off its contract's rate, the worst under-charge first."""

    rows: tuple[BilledRate, ...]

    @property
    def minutes(self) -> int:
        return sum(row.minutes for row in self.rows)

    @property
    def billed_cents(self) -> int:
        return sum(row.billed_cents for row in self.rows)

    @property
    def under_charged(self) -> tuple[BilledRate, ...]:
        """The clients billed below the rate their contract pays."""
        return tuple(row for row in self.rows if (row.drift_cents or 0) < 0)


def rate_drift(database: Database, *, start: date, end: date) -> RateDrift:
    """The clients whose billed hour is not the hour their contract pays."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    rows: list[BilledRate] = []
    for line in billing_reports.billed_lines_by_client(database, start=start, end=end):
        minutes = int(str(line["minutes"]))
        if minutes <= 0:
            continue
        client = party_store.find_client(database, str(line["client"]))
        if client is None:
            continue
        funder = party_store.get_funder(database, client.funder_id)
        rate = rate_store.rate_on(
            database,
            rate_store.FUNDER_SCHEDULE,
            funder.id,
            end,
            fallback_cents=funder.hourly_rate_cents,
        )
        billed = BilledRate(
            client_reference=client.reference,
            client_name=client.name,
            minutes=minutes,
            billed_cents=int(str(line["amount"])),
            contract_rate_cents=rate,
        )
        if billed.drift_cents:
            rows.append(billed)
    return RateDrift(
        rows=tuple(sorted(rows, key=lambda row: (row.drift_cents or 0, row.client_reference)))
    )
