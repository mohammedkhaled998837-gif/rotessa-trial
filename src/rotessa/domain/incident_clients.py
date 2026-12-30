"""Which clients incidents happen to.

The mix says what kind of incident happens and the trend says whether there are more of
them; the client is who a review talks about. One client with six falls in a quarter is a
care plan to rewrite, and the same six spread across six clients is a training problem. No
report in the agency says which it is.

The count is of the incidents recorded against the client in the window, with the serious
ones beside it and the last day something happened, so a name that has gone quiet is
visible as well as one that has not.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.specs.enums import IncidentSeverity
from rotessa.store import incidents as incident_store
from rotessa.store import parties as client_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class ClientIncidents:
    """One client's incidents in the window."""

    client_reference: str
    client_name: str
    incidents: int
    serious: int
    last_on: date

    @property
    def serious_bp(self) -> int:
        """The serious incidents as a share of the client's, in basis points."""
        if self.incidents == 0:
            return 0
        return round(self.serious * 10_000 / self.incidents)


@dataclass(frozen=True, slots=True)
class IncidentClientReport:
    """A window's incidents by client, the most incidents first."""

    clients: tuple[ClientIncidents, ...]

    @property
    def incidents(self) -> int:
        return sum(row.incidents for row in self.clients)

    @property
    def serious(self) -> int:
        return sum(row.serious for row in self.clients)


def incident_clients(database: Database, *, start: date, end: date) -> IncidentClientReport:
    """The incidents in the window, one client at a time, the most first."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    counted: dict[str, list[int]] = {}
    last: dict[str, date] = {}
    for incident in incident_store.between(database, start=start, end=end):
        entry = counted.setdefault(incident.client_id, [0, 0])
        entry[0] += 1
        if incident.severity is IncidentSeverity.HIGH:
            entry[1] += 1
        seen = last.get(incident.client_id)
        if seen is None or incident.occurred_on > seen:
            last[incident.client_id] = incident.occurred_on
    rows: list[ClientIncidents] = []
    for client_id, (incidents, serious) in counted.items():
        client = client_store.get_client(database, client_id)
        rows.append(
            ClientIncidents(
                client_reference=client.reference,
                client_name=client.name,
                incidents=incidents,
                serious=serious,
                last_on=last[client_id],
            )
        )
    return IncidentClientReport(
        clients=tuple(sorted(rows, key=lambda row: (-row.incidents, row.client_reference)))
    )
