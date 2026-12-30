"""The clients on the books with no care plan behind their visits.

The plan value report prices the plans that exist and the review reports chase the ones that are
overdue. A client with no plan at all appears in neither: their care is being delivered, the rota
was written from something, and there is no document saying what was agreed, so nothing can be
reviewed, priced or defended when the funder asks.

A client counts when their care is active and no plan of theirs is active.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.specs.enums import ClientStatus
from rotessa.store import parties as client_store
from rotessa.store import plans as plan_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class ClientWithoutPlan:
    """One active client with nothing planned for them."""

    client_reference: str
    client_name: str
    funder_reference: str
    last_visit_on: date | None


@dataclass(frozen=True, slots=True)
class ClientNoPlan:
    """Every active client with no active plan, the one seen most recently first."""

    rows: tuple[ClientWithoutPlan, ...]

    @property
    def clients(self) -> int:
        return len(self.rows)


def client_no_plan(database: Database, *, as_of: date) -> ClientNoPlan:
    """Which active clients have no active care plan."""
    seen = visit_store.last_completed_by_client(database, as_of=as_of)
    rows: list[ClientWithoutPlan] = []
    for client in client_store.list_clients(database, status=ClientStatus.ACTIVE):
        if plan_store.active_plan_for(database, client.id) is not None:
            continue
        rows.append(
            ClientWithoutPlan(
                client_reference=client.reference,
                client_name=client.name,
                funder_reference=client_store.get_funder(database, client.funder_id).reference,
                last_visit_on=seen.get(client.id),
            )
        )
    rows.sort(key=lambda row: (row.last_visit_on is None, row.client_reference))
    return ClientNoPlan(rows=tuple(rows))
