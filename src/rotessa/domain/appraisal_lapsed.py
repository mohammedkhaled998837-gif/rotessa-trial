"""Which carers are past their appraisal, or have never had one.

The supervision reports count one-to-ones and spot checks with the rest. An appraisal is the annual
conversation a carer is entitled to, and the one that goes missing when a team is busy: a carer
whose last appraisal was due two years ago reads as supervised in every other report.

A carer is past their appraisal when the day their latest appraisal said the next was due has
passed, and counted as never appraised when no appraisal is on record.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta

from rotessa.specs.enums import CarerStatus, SupervisionKind
from rotessa.store import carers as carer_store
from rotessa.store import supervisions as supervision_store
from rotessa.store.database import Database
from rotessa.store.records import Supervision


@dataclass(frozen=True, slots=True)
class LapsedAppraisal:
    """One carer and where their appraisal stands."""

    carer_reference: str
    last_held_on: date | None
    next_due_on: date | None
    days_over: int

    @property
    def never(self) -> bool:
        return self.last_held_on is None


@dataclass(frozen=True, slots=True)
class AppraisalLapsed:
    """Every carer past an appraisal, the longest overdue first."""

    as_of: date
    rows: tuple[LapsedAppraisal, ...]

    @property
    def carers(self) -> int:
        return len(self.rows)

    @property
    def never_appraised(self) -> int:
        return sum(1 for row in self.rows if row.never)


def appraisal_lapsed(
    database: Database, *, as_of: date, lookback_days: int = 1095
) -> AppraisalLapsed:
    """Which active carers are past their appraisal as of a day."""
    active = carer_store.list_carers(database, status=CarerStatus.ACTIVE)
    records: Sequence[Supervision] = supervision_store.between(
        database, start=as_of - timedelta(days=lookback_days), end=as_of
    )

    latest: dict[str, Supervision] = {}
    for record in records:
        if record.kind is not SupervisionKind.APPRAISAL:
            continue
        held = latest.get(record.carer_id)
        if held is None or record.held_on > held.held_on:
            latest[record.carer_id] = record

    rows: list[LapsedAppraisal] = []
    for carer in active:
        appraisal = latest.get(carer.id)
        if appraisal is None:
            rows.append(
                LapsedAppraisal(
                    carer_reference=carer.reference,
                    last_held_on=None,
                    next_due_on=None,
                    days_over=0,
                )
            )
            continue
        if appraisal.next_due_on >= as_of:
            continue
        rows.append(
            LapsedAppraisal(
                carer_reference=carer.reference,
                last_held_on=appraisal.held_on,
                next_due_on=appraisal.next_due_on,
                days_over=(as_of - appraisal.next_due_on).days,
            )
        )
    rows.sort(key=lambda row: (-row.days_over, row.carer_reference))
    return AppraisalLapsed(as_of=as_of, rows=tuple(rows))
