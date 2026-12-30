"""How much of the rota one client carries.

The client delivery report says whether each client got the care their plan asks for and the
client billing report says what they are worth. Neither says how much of the agency's work one
client is: a client taking a fifth of the delivered hours is a client whose review, whose
complaint or whose funder can take a fifth of the rota with them.

The hours are the minutes actually delivered in the window, so a client whose plan was not met
carries less of the rota than the plan says, which is the honest reading of what the agency
did.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import parties as client_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class ClientHours:
    """One client's delivered care in the window."""

    client_reference: str
    client_name: str
    visits: int
    minutes: int


@dataclass(frozen=True, slots=True)
class ClientHoursShare:
    """A window's delivered care by client, the largest first."""

    clients: tuple[ClientHours, ...]

    @property
    def minutes(self) -> int:
        return sum(row.minutes for row in self.clients)

    @property
    def visits(self) -> int:
        return sum(row.visits for row in self.clients)

    def share_bp(self, client: ClientHours) -> int:
        """The share of the window's delivered minutes this client took, in basis points."""
        if self.minutes == 0:
            return 0
        return round(client.minutes * 10_000 / self.minutes)


def client_hours_share(database: Database, *, start: date, end: date) -> ClientHoursShare:
    """Each client's delivered minutes and its share of the rota, the largest first."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    counted: dict[str, list[int]] = {}
    for visit in visit_store.between(
        database, start=start, end=end, states=(VisitState.COMPLETED,)
    ):
        delivered = visit.minutes_delivered or 0
        if delivered <= 0:
            continue
        entry = counted.setdefault(visit.client_id, [0, 0])
        entry[0] += 1
        entry[1] += delivered
    rows: list[ClientHours] = []
    for client_id, (visits, minutes) in counted.items():
        client = client_store.get_client(database, client_id)
        rows.append(
            ClientHours(
                client_reference=client.reference,
                client_name=client.name,
                visits=visits,
                minutes=minutes,
            )
        )
    return ClientHoursShare(
        clients=tuple(sorted(rows, key=lambda row: (-row.minutes, row.client_reference)))
    )
