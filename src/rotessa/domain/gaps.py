"""What the rota is missing, visit by visit.

The cover report says how many visits were placed. A coordinator standing at
seven in the morning needs the other thing: which visits have nobody, on which
day, and the one reason that is stopping a carer from taking each of them. That
is what this module produces, and it is the difference between "82% covered"
and knowing which three phone calls to make.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.domain.coverage import candidates
from rotessa.errors import InputError
from rotessa.store import parties as party_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class Gap:
    """One unassigned visit and why nobody has taken it."""

    visit_id: str
    client_reference: str
    visit_date: date
    window: str
    task: str
    reason: str
    eligible_carers: int


def unassigned(database: Database, *, start: date, end: date) -> list[Gap]:
    """Every unassigned visit in a window, with the reason it is unassigned."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"start": start.isoformat(), "end": end.isoformat()},
        )
    gaps: list[Gap] = []
    for visit in visit_store.unassigned_between(database, start=start, end=end):
        client = party_store.get_client(database, visit.client_id)
        available, refused = candidates(database, visit)
        if available:
            reason = "a carer is free but the visit has not been assigned"
        elif refused:
            reason = refused[0].reason
        else:
            reason = "no active carers on the books"
        gaps.append(
            Gap(
                visit_id=visit.id,
                client_reference=client.reference,
                visit_date=visit.visit_date,
                window=visit.window,
                task=visit.task,
                reason=reason,
                eligible_carers=len(available),
            )
        )
    return gaps
