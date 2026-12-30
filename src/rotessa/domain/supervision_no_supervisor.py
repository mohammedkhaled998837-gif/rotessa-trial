"""The supervision conversations with nobody named as the supervisor.

A supervision record is the agency's evidence that a carer was seen, by whom, and when. The name is
what makes it evidence: an inspector asks who held the conversation, and a carer asking for support
asks for the same person again. The field is free text, so a session can be logged with it empty and
still count as done.

A session counts when it was held in the window and the supervisor is blank.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import carers as carer_store
from rotessa.store import supervisions as supervision_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class SupervisionWithoutSupervisor:
    """One session with nobody named on it."""

    supervision_id: str
    carer_reference: str
    held_on: date
    kind: str
    next_due_on: date


@dataclass(frozen=True, slots=True)
class SupervisionNoSupervisor:
    """Every such session, the earliest held first."""

    rows: tuple[SupervisionWithoutSupervisor, ...]
    held: int

    @property
    def sessions(self) -> int:
        return len(self.rows)

    @property
    def share(self) -> float:
        """The percentage of the window's sessions with nobody named."""
        if self.held == 0:
            return 0.0
        return round(100 * self.sessions / self.held, 1)


def supervision_no_supervisor(
    database: Database, *, start: date, end: date
) -> SupervisionNoSupervisor:
    """Which supervisions held in the window name no supervisor."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    held = 0
    rows: list[SupervisionWithoutSupervisor] = []
    for session in supervision_store.between(database, start=start, end=end):
        held += 1
        if (session.supervisor or "").strip():
            continue
        rows.append(
            SupervisionWithoutSupervisor(
                supervision_id=session.id,
                carer_reference=carer_store.get(database, session.carer_id).reference,
                held_on=session.held_on,
                kind=str(session.kind),
                next_due_on=session.next_due_on,
            )
        )
    rows.sort(key=lambda row: (row.held_on, row.carer_reference))
    return SupervisionNoSupervisor(rows=tuple(rows), held=held)
