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

from rotessa.domain.funding import charge_for
from rotessa.domain.invoice_history_rates import legacy_charge
from rotessa.errors import InputError
from rotessa.store import invoice_visits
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
    totals: dict[str, list[int]] = {}
    for line in invoice_visits.funded_movements(database, start, end):
        client = party_store.find_client(database, line["client_reference"])
        if client is None:
            continue
        funder = party_store.get_funder(database, line["funder_id"])
        first = date.fromisoformat(line["period_start"])
        expected = legacy_charge(
            database, line["invoice_id"], client.id, funder.id, first, line["minutes"]
        )
        if expected is None:
            detail = invoice_visits.detail(database, line["invoice_id"], client.id)
            portions = [
                (date.fromisoformat(r["visit_date"]), r["funded"])
                for r in detail
                if r["rate_cents"] == line["rate_cents"]
            ]
            rates: dict[int, int] = {}
            for day, minutes in portions or [(first, line["minutes"])]:
                rate = rate_store.rate_on(
                    database,
                    rate_store.FUNDER_SCHEDULE,
                    funder.id,
                    day,
                    fallback_cents=funder.hourly_rate_cents,
                )
                rates[rate] = rates.get(rate, 0) + minutes
            expected = sum(charge_for(minutes, rate) for rate, minutes in rates.items())
        entry = totals.setdefault(client.reference, [0, 0, 0])
        for index, value in enumerate((line["minutes"], line["amount_cents"], expected)):
            entry[index] += line["direction"] * value
    for reference, (minutes, amount, expected) in totals.items():
        if minutes > 0 and amount != expected:
            customer = party_store.find_client(database, reference)
            if customer:
                rows.append(
                    BilledRate(reference, customer.name, minutes, amount, expected * 60 // minutes)
                )
    return RateDrift(
        rows=tuple(sorted(rows, key=lambda row: (row.drift_cents or 0, row.client_reference)))
    )
