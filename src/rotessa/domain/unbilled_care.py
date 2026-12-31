"""Care that reached a client and never reached an invoice.

Every money report starts from the invoices, so care that was delivered and never billed is
invisible to all of them: it costs the carer's pay and returns nothing, and no ageing report can
show it because there is no debt to age.

The hours report puts the agency's delivered hours against its billed ones a month at a time.
This is the same question asked about a client, because the agency's own month can hide a client
nobody billed while another was billed twice.

The two sides are read from their own dates: care is delivered on the day of the visit, and it
is billed on the invoice that covers it, which is issued later. A window read this way is a
comparison rather than a reconciliation, and the gap is a lead to follow rather than a loss.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.domain.day_rates import DayRates
from rotessa.errors import InputError
from rotessa.money import round_half_away
from rotessa.store import billing_reports
from rotessa.store import care as care_store
from rotessa.store import parties as party_store
from rotessa.store.database import Database

#: Every client is read, because a client nobody billed is exactly what this asks about.
CLIENT_LIMIT = 2000


@dataclass(frozen=True, slots=True)
class UnbilledClient:
    """One client's delivered care against what was billed for it."""

    client_reference: str
    client_name: str
    delivered_minutes: int
    billed_minutes: int
    unbilled_value_cents: int

    @property
    def unbilled_minutes(self) -> int:
        """Minutes delivered beyond the minutes billed; nothing when billing ran ahead."""
        return max(self.delivered_minutes - self.billed_minutes, 0)


@dataclass(frozen=True, slots=True)
class UnbilledCare:
    """Every client with care nobody billed, the biggest gap first."""

    rows: tuple[UnbilledClient, ...]

    @property
    def unbilled_minutes(self) -> int:
        return sum(row.unbilled_minutes for row in self.rows)

    @property
    def unbilled_value_cents(self) -> int:
        return sum(row.unbilled_value_cents for row in self.rows)


def unbilled_care(database: Database, *, start: date, end: date) -> UnbilledCare:
    """Each client's delivered care against the minutes billed for them in the window."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    rates = DayRates(database)
    delivered: dict[str, int] = {}
    worth: dict[str, int] = {}
    for movement in care_store.care_movements(database, start=start, end=end):
        visit = movement.visit
        delivered[visit.client_id] = delivered.get(visit.client_id, 0) + movement.minutes
        worth[visit.client_id] = worth.get(visit.client_id, 0) + movement.minutes * rates.contract(
            visit.client_id, visit.visit_date
        )
    billed = {
        str(row["client"]): int(str(row["minutes"]))
        for row in billing_reports.billed_lines_by_client(database, start=start, end=end)
    }
    rows: list[UnbilledClient] = []
    for client in party_store.list_clients(database):
        care = delivered.get(client.id, 0)
        if care <= 0:
            continue
        charged = billed.get(client.reference, 0)
        if care <= charged:
            continue
        # The lines name minutes and not days, so the open part takes the window's average rate.
        rows.append(
            UnbilledClient(
                client_reference=client.reference,
                client_name=client.name,
                delivered_minutes=care,
                billed_minutes=charged,
                unbilled_value_cents=round_half_away(
                    (care - charged) * worth[client.id], care * 60
                ),
            )
        )
    return UnbilledCare(
        rows=tuple(sorted(rows, key=lambda row: (-row.unbilled_value_cents, row.client_reference)))
    )
