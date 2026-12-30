"""How long it has been since somebody last visited each client.

The plan reports say whether the care a client is owed arrived. This one asks the other
question, the one a duty manager asks when a name has not come up in a while: which of the
people we are paid to look after has not been seen at all. A client whose plan has quietly
stopped being generated, or whose visits are being cancelled week after week, disappears
from every delivered-care report and shows up here.

A client nobody has ever visited is kept apart from one who has been left a long time,
because a first visit that has not happened yet is a different problem from a visit that
stopped.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.specs.enums import ClientStatus
from rotessa.store import parties as client_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database

#: Days without a visit before a client is worth a look, when the caller does not say.
DEFAULT_DAYS = 21


@dataclass(frozen=True, slots=True)
class SilentClient:
    """An active client, the last day somebody was with them, and how long ago that was."""

    client_reference: str
    client_name: str
    last_visit_on: date | None
    days_since: int | None

    @property
    def never_visited(self) -> bool:
        return self.last_visit_on is None


def client_silence(database: Database, *, as_of: date, days: int) -> list[SilentClient]:
    """Active clients nobody has visited for more than ``days``, the longest silence first.

    The clients with no completed visit at all come last: they are a gap, but the office
    already knows a new client is waiting, while a client who was being seen and then
    stopped is the one that gets missed.
    """
    if days < 0:
        raise InputError("the days must not be negative", context={"field": "days", "value": days})
    last_seen = visit_store.last_completed_by_client(database, as_of=as_of)
    silent: list[SilentClient] = []
    for client in client_store.list_clients(database, status=ClientStatus.ACTIVE):
        last_on = last_seen.get(client.id)
        if last_on is None:
            silent.append(
                SilentClient(
                    client_reference=client.reference,
                    client_name=client.name,
                    last_visit_on=None,
                    days_since=None,
                )
            )
            continue
        since = (as_of - last_on).days
        if since <= days:
            continue
        silent.append(
            SilentClient(
                client_reference=client.reference,
                client_name=client.name,
                last_visit_on=last_on,
                days_since=since,
            )
        )
    return sorted(
        silent,
        key=lambda row: (
            row.never_visited,
            -(row.days_since or 0),
            row.client_reference,
        ),
    )
