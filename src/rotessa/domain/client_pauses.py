"""How many days each client's care was suspended, and the visits that went with them.

A pause is a stretch of days when a client's care is suspended: a hospital stay, a holiday, a
family taking over. The rota cancels the visits and the invoice stops billing them, and neither
says how much of the year a client spent paused.

The days are counted inside the window only, so a pause that straddles its start or its end is
counted for the part that falls inside. The visits are the ones actually cancelled on a paused
day, which is what the pause cost the rota.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import parties as party_store
from rotessa.store import pauses as pause_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database

#: Every client is read: a client who has never paused has nothing to show, which is the answer.
CLIENT_LIMIT = 2000


@dataclass(frozen=True, slots=True)
class ClientPause:
    """One client's pauses in the window and the visits they cancelled."""

    client_reference: str
    client_name: str
    pauses: int
    days: int
    longest_days: int
    cancelled_visits: int
    cancelled_minutes: int


@dataclass(frozen=True, slots=True)
class PauseBook:
    """Every client whose care paused in the window, the most days first."""

    rows: tuple[ClientPause, ...]

    @property
    def days(self) -> int:
        return sum(row.days for row in self.rows)

    @property
    def cancelled_visits(self) -> int:
        return sum(row.cancelled_visits for row in self.rows)


def client_pauses(database: Database, *, start: date, end: date) -> PauseBook:
    """How long each client's care was suspended in the window, and what it cancelled."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    spans: dict[str, list[tuple[date, date]]] = {}
    for pause in pause_store.spanning_between(database, start=start, end=end):
        first = max(pause.starts_on, start)
        last = min(pause.ends_on, end)
        if last < first:
            continue
        spans.setdefault(pause.client_id, []).append((first, last))
    cancelled: dict[str, list[int]] = {}
    for visit in visit_store.cancelled_between(database, start=start, end=end):
        for first, last in spans.get(visit.client_id, []):
            if first <= visit.visit_date <= last:
                running = cancelled.setdefault(visit.client_id, [0, 0])
                running[0] += 1
                running[1] += visit.duration_minutes
                break
    names: dict[str, tuple[str, str]] = {}
    rows: list[ClientPause] = []
    for client_id, windows in spans.items():
        if client_id not in names:
            client = party_store.get_client(database, client_id)
            names[client_id] = (client.reference, client.name)
        counted = cancelled.get(client_id, [0, 0])
        rows.append(
            ClientPause(
                client_reference=names[client_id][0],
                client_name=names[client_id][1],
                pauses=len(windows),
                days=sum((last - first).days + 1 for first, last in windows),
                longest_days=max((last - first).days + 1 for first, last in windows),
                cancelled_visits=counted[0],
                cancelled_minutes=counted[1],
            )
        )
    return PauseBook(rows=tuple(sorted(rows, key=lambda row: (-row.days, row.client_reference))))
