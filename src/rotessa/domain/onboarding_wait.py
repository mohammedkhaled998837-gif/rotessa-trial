"""How long a client waits between the plan starting and the first visit.

A plan that starts on a Monday and a first visit three weeks later is three weeks of care
the agency was paid to provide and did not, and it is the kind of gap nobody notices while
it is happening because the client is not on the rota yet. The silence report cannot see it
either: that report starts from clients whose visits stopped, and these never started.

The wait is counted from the day the plan starts to the day of the first completed visit,
both counted as dates. A client whose plan has started and who has not been seen at all is
still waiting, which is the answer worth reading first.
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
class OnboardingWait:
    """One client's plan start, the first visit, and the days between them."""

    client_reference: str
    client_name: str
    plan_started_on: date
    first_visit_on: date | None
    waiting_days: int | None

    @property
    def still_waiting(self) -> bool:
        return self.first_visit_on is None


def onboarding_wait(database: Database, *, as_of: date) -> list[OnboardingWait]:
    """The wait for every client whose plan has started, still waiting first.

    A plan that starts after the day the question is asked is left out: nothing has been
    promised yet, so nothing is late.
    """
    firsts = visit_store.first_completed_by_client(database)
    rows: list[OnboardingWait] = []
    for client in client_store.list_clients(database, status=ClientStatus.ACTIVE):
        plan = plan_store.active_plan_for(database, client.id)
        if plan is None or plan.starts_on > as_of:
            continue
        first_on = firsts.get(client.id)
        if first_on is not None and first_on < plan.starts_on:
            first_on = None
        rows.append(
            OnboardingWait(
                client_reference=client.reference,
                client_name=client.name,
                plan_started_on=plan.starts_on,
                first_visit_on=first_on,
                waiting_days=None if first_on is None else (first_on - plan.starts_on).days,
            )
        )
    return sorted(
        rows,
        key=lambda row: (not row.still_waiting, -(row.waiting_days or 0), row.client_reference),
    )
