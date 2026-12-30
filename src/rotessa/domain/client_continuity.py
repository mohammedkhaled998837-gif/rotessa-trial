"""How many different carers a client's care arrives with.

Continuity is the thing home care sells and the rota quietly spends. Nobody books a client
onto six carers; it happens a week at a time, and by the time it is visible the client has
already told somebody. The report counts what the delivered visits say: how many carers came,
how much of the care the most frequent one carried, and how many of them were new to that
client.

A visit counts when it was delivered, so a planned visit nobody attended neither breaks nor
makes continuity, and a carer is new when the first care they ever delivered for that client
falls inside the window.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.store import visit_reports
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class ClientContinuity:
    """One client's window, counted by carer."""

    client_reference: str
    client_name: str
    visits: int
    carers: int
    top_carer_reference: str
    top_carer_visits: int
    new_carers: int

    @property
    def top_share_bp(self) -> int:
        """How much of the care the most frequent carer carried, in basis points."""
        if self.visits == 0:
            return 0
        return round(self.top_carer_visits * 10_000 / self.visits)


@dataclass(frozen=True, slots=True)
class _CarerVisits:
    """One carer's delivered visits for one client, as the query returned them."""

    client_reference: str
    client_name: str
    carer_reference: str
    visits: int
    first_ever: date


@dataclass(frozen=True, slots=True)
class ClientContinuityReport:
    """Every client with delivered care in the window, least continuous first."""

    start: date
    end: date
    rows: tuple[ClientContinuity, ...]

    @property
    def clients(self) -> int:
        return len(self.rows)

    @property
    def new_carers(self) -> int:
        return sum(row.new_carers for row in self.rows)

    @property
    def visits(self) -> int:
        return sum(row.visits for row in self.rows)


def client_continuity(database: Database, *, start: date, end: date) -> ClientContinuityReport:
    """How many carers each client's delivered care came from."""
    by_client: dict[str, list[_CarerVisits]] = {}
    for row in visit_reports.carer_visits_per_client(database, start=start, end=end):
        by_client.setdefault(str(row["client_id"]), []).append(
            _CarerVisits(
                client_reference=str(row["client_reference"]),
                client_name=str(row["client_name"]),
                carer_reference=str(row["carer_reference"]),
                visits=int(row["visits"]),
                first_ever=date.fromisoformat(str(row["first_ever"])),
            )
        )
    rows = []
    for carers in by_client.values():
        top = max(carers, key=lambda carer: (carer.visits, carer.carer_reference))
        rows.append(
            ClientContinuity(
                client_reference=carers[0].client_reference,
                client_name=carers[0].client_name,
                visits=sum(carer.visits for carer in carers),
                carers=len(carers),
                top_carer_reference=top.carer_reference,
                top_carer_visits=top.visits,
                new_carers=sum(1 for carer in carers if carer.first_ever >= start),
            )
        )
    rows.sort(key=lambda row: (-row.new_carers, -row.carers, row.client_reference))
    return ClientContinuityReport(start=start, end=end, rows=tuple(rows))
