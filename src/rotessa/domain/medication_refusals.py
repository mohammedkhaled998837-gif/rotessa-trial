"""Which clients refuse their medicine, and how often.

The medication gaps report says which doses nobody answered for and the outcomes report says what
the answers were across the agency. Neither says who the refusals belong to, and a refusal is a
conversation with a person: one client refusing half their doses is a care plan to revisit, and a
handful of refusals spread across the book is a different month.

A refusal is counted where the outcome says so; a dose withheld or unavailable is a supply or a
clinical decision rather than a refusal, and it is counted beside it rather than inside it.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.specs.enums import MedOutcome
from rotessa.store import medication as medication_store
from rotessa.store import parties as party_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class ClientRefusals:
    """One client's recorded doses and the ones that were refused."""

    client_reference: str
    client_name: str
    doses: int
    refused: int
    withheld: int

    @property
    def refused_bp(self) -> int:
        """The share of the client's recorded doses that were refused, in basis points."""
        if self.doses <= 0:
            return 0
        return round(self.refused * 10_000 / self.doses)


@dataclass(frozen=True, slots=True)
class MedicationRefusals:
    """Every client with a refusal in the window, the highest share first."""

    rows: tuple[ClientRefusals, ...]

    @property
    def refused(self) -> int:
        return sum(row.refused for row in self.rows)

    @property
    def doses(self) -> int:
        return sum(row.doses for row in self.rows)


def medication_refusals(database: Database, *, start: date, end: date) -> MedicationRefusals:
    """How often each client refused a dose in the window."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    counted: dict[str, list[int]] = {}
    for event in medication_store.events_between(database, start=start, end=end):
        running = counted.setdefault(event.client_id, [0, 0, 0])
        running[0] += 1
        if event.outcome is MedOutcome.REFUSED:
            running[1] += 1
        elif event.outcome is MedOutcome.WITHHELD:
            running[2] += 1
    rows: list[ClientRefusals] = []
    for client_id, (doses, refused, withheld) in counted.items():
        if refused == 0:
            continue
        client = party_store.get_client(database, client_id)
        rows.append(
            ClientRefusals(
                client_reference=client.reference,
                client_name=client.name,
                doses=doses,
                refused=refused,
                withheld=withheld,
            )
        )
    return MedicationRefusals(
        rows=tuple(
            sorted(rows, key=lambda row: (-row.refused_bp, -row.refused, row.client_reference))
        )
    )
