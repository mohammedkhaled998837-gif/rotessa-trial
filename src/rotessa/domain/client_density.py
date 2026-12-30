"""Where the clients are, and how much care each area carries.

A rota is built on a map before it is built on a spreadsheet: two clients in the same
postcode district can share a carer's morning, and two clients forty minutes apart cannot,
however well the skills match. The density is the first question a coordinator asks when a
new client arrives, and the last thing anybody writes down.

The district is the outward part of the postcode, which is the part that means a
neighbourhood rather than a street. A client with no postcode is kept in its own row: it is
a client the rota cannot place, which is worth seeing.
"""

from __future__ import annotations

from dataclasses import dataclass

from rotessa.specs.enums import ClientStatus
from rotessa.store import parties as party_store
from rotessa.store import plans as plan_store
from rotessa.store.database import Database

#: What a client with nothing in the postcode column is counted under.
NO_POSTCODE = "no postcode"


@dataclass(frozen=True, slots=True)
class AreaClients:
    """One postcode district: how many clients it holds and what their plans ask for."""

    area: str
    clients: int
    planned_minutes_per_week: int

    @property
    def minutes_per_client(self) -> int:
        """The care a client in this area carries, on average, in whole minutes."""
        if self.clients == 0:
            return 0
        return self.planned_minutes_per_week // self.clients


def district(postcode: str | None) -> str:
    """The outward part of a postcode, which is the part that names a neighbourhood."""
    if postcode is None or not postcode.strip():
        return NO_POSTCODE
    return postcode.strip().split()[0].upper()


def client_density(database: Database) -> list[AreaClients]:
    """Every active client grouped by postcode district, the busiest area first."""
    totals: dict[str, list[int]] = {}
    for client in party_store.list_clients(database, status=ClientStatus.ACTIVE):
        area = district(client.postcode)
        entry = totals.setdefault(area, [0, 0])
        entry[0] += 1
        plan = plan_store.active_plan_for(database, client.id)
        if plan is not None:
            entry[1] += plan_store.planned_minutes_per_week(database, plan.id)
    return [
        AreaClients(area=area, clients=counts[0], planned_minutes_per_week=counts[1])
        for area, counts in sorted(totals.items(), key=lambda item: (-item[1][0], item[0]))
    ]
