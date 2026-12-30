"""What an hour of a client's care leaves, client by client.

The client margin report says what each client made over a window and the hour report says what the
agency's own hour left. Neither answers the question a care plan review asks: this client is
profitable, but is the hour behind it thin?

The figures are the client margin report's own, read against the care delivered to that client, so
the two reports cannot disagree about the money. Only the denominator is new.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.domain.client_margin import client_margin
from rotessa.errors import InputError
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class ClientHour:
    """One client's billing, pay and the care they were earned on."""

    client_reference: str
    client_name: str
    delivered_minutes: int
    billed_cents: int
    pay_cents: int

    @property
    def margin_cents(self) -> int:
        return self.billed_cents - self.pay_cents

    @property
    def margin_per_hour_cents(self) -> int | None:
        """What an hour of this client's care left, or None when no care was delivered."""
        if self.delivered_minutes <= 0:
            return None
        return (self.margin_cents * 60) // self.delivered_minutes


@dataclass(frozen=True, slots=True)
class ClientHourMargin:
    """Every client, the thinnest hour first."""

    rows: tuple[ClientHour, ...]

    @property
    def delivered_minutes(self) -> int:
        return sum(row.delivered_minutes for row in self.rows)

    @property
    def margin_cents(self) -> int:
        return sum(row.margin_cents for row in self.rows)


def client_hour_margin(database: Database, *, start: date, end: date) -> ClientHourMargin:
    """Each client's billing and pay read against the care delivered to them."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    margins = client_margin(database, start=start, end=end)
    rows = [
        ClientHour(
            client_reference=row.client_reference,
            client_name=row.client_name,
            delivered_minutes=row.delivered_minutes,
            billed_cents=row.billed_cents,
            pay_cents=row.pay_cents,
        )
        for row in margins.clients
    ]
    return ClientHourMargin(
        rows=tuple(
            sorted(
                rows,
                key=lambda row: (
                    row.margin_per_hour_cents is None,
                    row.margin_per_hour_cents or 0,
                    row.client_reference,
                ),
            )
        )
    )
