"""The pay rate and the contract rate of a visit's own day.

A report that prices past care reads the rate in force on the day the care was given, so a
raise in January leaves December's cost and value as they were.
"""

from __future__ import annotations

from datetime import date

from rotessa.store import carers as carer_store
from rotessa.store import parties as party_store
from rotessa.store import rates as rate_store
from rotessa.store.database import Database


class DayRates:
    """Hourly rates in cents, each carer's and each client's day read once."""

    def __init__(self, database: Database) -> None:
        self._database = database
        self._pay: dict[tuple[str, date], int] = {}
        self._contract: dict[tuple[str, date], int] = {}

    def pay(self, carer_id: str, on: date) -> int:
        """What an hour of this carer's work was paid on that day."""
        key = (carer_id, on)
        if key not in self._pay:
            carer = carer_store.get(self._database, carer_id)
            self._pay[key] = rate_store.rate_on(
                self._database,
                rate_store.CARER_SCHEDULE,
                carer.id,
                on,
                fallback_cents=carer.pay_rate_cents,
            )
        return self._pay[key]

    def contract(self, client_id: str, on: date) -> int:
        """What an hour of care for this client was charged on that day."""
        key = (client_id, on)
        if key not in self._contract:
            client = party_store.get_client(self._database, client_id)
            funder = party_store.get_funder(self._database, client.funder_id)
            self._contract[key] = rate_store.rate_on(
                self._database,
                rate_store.FUNDER_SCHEDULE,
                funder.id,
                on,
                fallback_cents=funder.hourly_rate_cents,
            )
        return self._contract[key]
