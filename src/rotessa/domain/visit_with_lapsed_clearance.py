"""The visits delivered by a carer whose clearance had lapsed.

A background check certificate has an expiry on the record, and the agency's own rule is that
nobody works with vulnerable adults on a lapsed one. A visit delivered after that date is care
given by somebody the file says is not cleared to give it. The clearance reports say a
certificate has lapsed and the rota says the visit happened; this joins the two.

A visit counts when it was delivered in the window and the clearance in force for that carer on
that day had already expired.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.errors import InputError
from rotessa.store import carers as carer_store
from rotessa.store import credentials as credential_store
from rotessa.store import parties as client_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import CarerCredential


@dataclass(frozen=True, slots=True)
class VisitWithLapsedClearance:
    """One delivered visit and the clearance that had run out."""

    visit_id: str
    carer_reference: str
    client_reference: str
    visit_date: date
    kind: str
    expired_on: date
    days_lapsed: int


@dataclass(frozen=True, slots=True)
class VisitWithLapsedClearanceReport:
    """Every such visit and clearance, the earliest first."""

    rows: tuple[VisitWithLapsedClearance, ...]
    visits: int

    @property
    def lapses(self) -> int:
        return len(self.rows)

    @property
    def carers(self) -> int:
        return len({row.carer_reference for row in self.rows})


def _in_force(records: list[CarerCredential], day_on: date) -> CarerCredential | None:
    """The clearance for one kind that was in force on a day, if any."""
    best: CarerCredential | None = None
    for record in records:
        if record.issued_on > day_on:
            continue
        if best is None or record.issued_on > best.issued_on:
            best = record
    return best


def visit_with_lapsed_clearance(
    database: Database, *, start: date, end: date
) -> VisitWithLapsedClearanceReport:
    """Which delivered visits ran on a clearance that had already expired."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    visits = visit_store.completed_between(database, start=start, end=end)
    by_carer: dict[str, dict[str, list[CarerCredential]]] = {}
    rows: list[VisitWithLapsedClearance] = []
    for visit in visits:
        if visit.carer_id is None:
            continue
        kinds = by_carer.get(visit.carer_id)
        if kinds is None:
            kinds = {}
            for entry in credential_store.for_carer(database, visit.carer_id):
                kinds.setdefault(str(entry.kind), []).append(entry)
            by_carer[visit.carer_id] = kinds
        carer_reference = carer_store.get(database, visit.carer_id).reference
        client_reference = client_store.get_client(database, visit.client_id).reference
        for kind, records in sorted(kinds.items()):
            record = _in_force(records, visit.visit_date)
            if record is None or record.expires_on is None:
                continue
            if record.expires_on >= visit.visit_date:
                continue
            rows.append(
                VisitWithLapsedClearance(
                    visit_id=visit.id,
                    carer_reference=carer_reference,
                    client_reference=client_reference,
                    visit_date=visit.visit_date,
                    kind=kind,
                    expired_on=record.expires_on,
                    days_lapsed=(visit.visit_date - record.expires_on).days,
                )
            )
    rows.sort(key=lambda row: (row.visit_date, row.carer_reference, row.kind))
    return VisitWithLapsedClearanceReport(rows=tuple(rows), visits=len(visits))
