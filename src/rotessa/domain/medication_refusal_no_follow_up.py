"""The refused doses nobody went back to.

A refused dose is a clinical event: the person said no, and somebody has to decide whether that is
the illness, the medicine or a change to report. The record shows the refusal and the note; what it
cannot show is whether anybody followed it up. A refusal with no later dose of the same medicine
recorded as given is a medicine that stopped and nobody wrote down why.

A refusal counts when it was due in the window and no later record for the same medicine says the
dose was given.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import coerce
from rotessa.store import medication as medication_store
from rotessa.store import parties as client_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class RefusalWithoutFollowUp:
    """One refused dose with nothing given afterwards."""

    event_id: str
    client_reference: str
    medicine: str
    due_on: date
    note: str


@dataclass(frozen=True, slots=True)
class MedicationRefusalNoFollowUp:
    """Every such refusal, the earliest first."""

    rows: tuple[RefusalWithoutFollowUp, ...]
    refusals: int

    @property
    def unfollowed(self) -> int:
        return len(self.rows)

    @property
    def clients(self) -> int:
        return len({row.client_reference for row in self.rows})


def medication_refusal_no_follow_up(
    database: Database, *, start: date, end: date
) -> MedicationRefusalNoFollowUp:
    """Which refused doses in the window were never given again."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    rows = [
        RefusalWithoutFollowUp(
            event_id=str(row["event_id"]),
            client_reference=client_store.get_client(database, str(row["client"])).reference,
            medicine=str(row["medicine"]),
            due_on=coerce.day(str(row["due_on"]), column="medication_events.due_on"),
            note=str(row["note"]),
        )
        for row in medication_store.refusals(database, start=start, end=end)
        if int(str(row["given_after"])) == 0
    ]
    return MedicationRefusalNoFollowUp(rows=tuple(rows), refusals=len(rows))
