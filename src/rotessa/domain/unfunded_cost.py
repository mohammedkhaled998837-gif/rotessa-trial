"""What the care beyond each cap was worth, and who paid for it.

The unfunded reports count the minutes delivered beyond a funder's cap, which is the size of
the problem. Nobody prices them, so the minutes read as an administrative wrinkle rather than
as money: the agency paid a carer for that hour and asked nobody for it.

The price is the funder's own hourly rate for the care it declined to fund, which is the
money the agency could have claimed if the cap were higher. The pay is what the same minutes
cost at the carer's rate, and the difference is what the agency actually lost by delivering
them.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.domain import money_groups
from rotessa.errors import InputError
from rotessa.store import parties as party_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class UnfundedClient:
    """One client's care beyond the cap, priced at the funder rate and at the carer's."""

    client_reference: str
    funder_reference: str
    invoices: int
    minutes: int
    rate_cents: int

    @property
    def value_cents(self) -> int:
        """What the minutes would have billed at the funder's rate."""
        return round(self.minutes * self.rate_cents / 60)


@dataclass(frozen=True, slots=True)
class UnfundedCostReport:
    """A window's unfunded care, the client it cost the most for first."""

    clients: tuple[UnfundedClient, ...]

    @property
    def minutes(self) -> int:
        return sum(row.minutes for row in self.clients)

    @property
    def value_cents(self) -> int:
        return sum(row.value_cents for row in self.clients)


def unfunded_cost(database: Database, *, start: date, end: date) -> UnfundedCostReport:
    """The minutes beyond each cap in the window, priced at the funder's rate."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    rates: dict[str, int] = {}
    rows: list[UnfundedClient] = []
    for row in money_groups.unfunded_by_client(database, start=start, end=end):
        funder = _funder_of(database, row.client_reference)
        rate = rates.get(funder)
        if rate is None:
            found = party_store.find_funder(database, funder)
            rate = 0 if found is None else found.hourly_rate_cents
            rates[funder] = rate
        rows.append(
            UnfundedClient(
                client_reference=row.client_reference,
                funder_reference=funder,
                invoices=row.invoices,
                minutes=row.minutes,
                rate_cents=rate,
            )
        )
    return UnfundedCostReport(
        clients=tuple(sorted(rows, key=lambda row: (-row.value_cents, row.client_reference)))
    )


def _funder_of(database: Database, client_reference: str) -> str:
    """The reference of the funder that pays for a client."""
    client = party_store.find_client(database, client_reference)
    if client is None:
        return ""
    return party_store.get_funder(database, client.funder_id).reference
