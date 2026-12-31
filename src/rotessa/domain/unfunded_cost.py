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

from rotessa.errors import InputError
from rotessa.money import round_half_away
from rotessa.store import billing_reports
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class UnfundedClient:
    """One client's care beyond the cap, priced at the funder rate and at the carer's."""

    client_reference: str
    funder_reference: str
    invoices: int
    minutes: int
    value_cents: int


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


def unfunded_minutes(database: Database, *, start: date, end: date) -> int:
    """The minutes beyond the cap on the bills for the window, which nobody pays for."""
    return sum(
        int(row["minutes"])
        for row in billing_reports.unfunded_by_care(database, start=start, end=end)
    )


def unfunded_cost(database: Database, *, start: date, end: date) -> UnfundedCostReport:
    """The minutes beyond each cap in the window, priced at the funder's rate."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    amounts: dict[tuple[str, str], list[int]] = {}
    invoices: dict[tuple[str, str], set[str]] = {}
    for row in billing_reports.unfunded_by_care(database, start=start, end=end):
        key = (row["client_reference"], row["funder"])
        invoices.setdefault(key, set()).add(row["number"])
        entry = amounts.setdefault(key, [0, 0])
        entry[0] += row["minutes"]
        entry[1] += round_half_away(row["minutes"] * row["rate_cents"], 60)
    rows = [
        UnfundedClient(client, funder, len(invoices[client, funder]), minutes, value)
        for (client, funder), (minutes, value) in amounts.items()
    ]
    return UnfundedCostReport(
        clients=tuple(sorted(rows, key=lambda row: (-row.value_cents, row.client_reference)))
    )
