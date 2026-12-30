"""Which clients refused their medicine, and what share of their doses that was.

The refusal trend says how many doses a month recorded and how many were refused. It does not say
who: a client who refuses half their doses is a conversation with the prescriber, a client with one
refusal in sixty is a bad morning, and both read as the same count in a month.

A refusal is a recorded dose with the refused outcome, read against the day it was due, and the
share is of every dose recorded for that client in the window.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.specs.enums import MedOutcome
from rotessa.store import medication as medication_store
from rotessa.store import parties as client_store
from rotessa.store.database import Database
from rotessa.store.records import MedicationEvent


@dataclass(frozen=True, slots=True)
class RefusingClient:
    """One client and the doses they refused."""

    client_reference: str
    refused: int
    doses: int

    @property
    def share(self) -> float | None:
        """The share of the client's recorded doses that was refused."""
        if self.doses == 0:
            return None
        return self.refused / self.doses


@dataclass(frozen=True, slots=True)
class RefusalClient:
    """Every client who refused a dose, the most refusals first."""

    rows: tuple[RefusingClient, ...]

    @property
    def refused(self) -> int:
        return sum(row.refused for row in self.rows)

    @property
    def clients(self) -> int:
        return len(self.rows)


def refusal_client(database: Database, *, start: date, end: date) -> RefusalClient:
    """Which clients refused doses in the window, and what share of their doses."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    events: Sequence[MedicationEvent] = medication_store.events_between(
        database, start=start, end=end
    )

    doses: dict[str, int] = {}
    refusals: dict[str, int] = {}
    for event in events:
        doses[event.client_id] = doses.get(event.client_id, 0) + 1
        if event.outcome is MedOutcome.REFUSED:
            refusals[event.client_id] = refusals.get(event.client_id, 0) + 1

    rows = [
        RefusingClient(
            client_reference=client_store.get_client(database, client_id).reference,
            refused=count,
            doses=doses[client_id],
        )
        for client_id, count in refusals.items()
    ]
    rows.sort(key=lambda row: (-row.refused, row.client_reference))
    return RefusalClient(rows=tuple(rows))
