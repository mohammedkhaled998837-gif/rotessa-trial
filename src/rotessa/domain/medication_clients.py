"""How much medicine each client is on.

The adherence report says what happened to the doses and the rounds report says how big the
rounds are. Neither says which clients carry them, and a client on nine medicines is a
client whose visits have to be timed, whose handover takes longer and whose notes are the
ones an inspection reads first.

Doses are counted from the prescriptions in force, so a medicine that started halfway
through the window contributes only its own days, and the days a day holds is the window's
length rather than a guess at attendance.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import medication as med_store
from rotessa.store import parties as client_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class ClientMedication:
    """One client's medicines and the doses they add up to."""

    client_reference: str
    client_name: str
    medicines: int
    doses: int
    days: int

    @property
    def doses_a_day_bp(self) -> int:
        """The doses this client holds on an average day, in hundredths, so 350 is 3.5."""
        if self.days == 0:
            return 0
        return round(self.doses * 100 / self.days)


@dataclass(frozen=True, slots=True)
class MedicationClientReport:
    """A window's medicine by client, the most doses first."""

    clients: tuple[ClientMedication, ...]

    @property
    def doses(self) -> int:
        return sum(row.doses for row in self.clients)

    @property
    def clients_seen(self) -> int:
        return len(self.clients)


def medication_clients(database: Database, *, start: date, end: date) -> MedicationClientReport:
    """The doses due in the window, one client at a time, the most first."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    days = (end - start).days + 1
    counted: dict[str, list[int]] = {}
    for medication in med_store.in_force_between(database, start=start, end=end):
        first = max(medication.starts_on, start)
        last = min(medication.ends_on or end, end)
        if last < first:
            continue
        entry = counted.setdefault(medication.client_id, [0, 0])
        entry[0] += 1
        entry[1] += (last - first).days + 1
    rows: list[ClientMedication] = []
    for client_id, (medicines, doses) in counted.items():
        client = client_store.get_client(database, client_id)
        rows.append(
            ClientMedication(
                client_reference=client.reference,
                client_name=client.name,
                medicines=medicines,
                doses=doses,
                days=days,
            )
        )
    return MedicationClientReport(
        clients=tuple(sorted(rows, key=lambda row: (-row.doses, row.client_reference)))
    )
