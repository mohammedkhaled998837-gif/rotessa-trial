"""What a pay run paid for against the care that was actually delivered.

A pay run is built from the visits behind it, and then it is a figure on its own: the minutes it
paid for and the money it moved. Nothing compares the two afterwards, so a run that paid for care
nobody delivered looks exactly like a run that did.

The delivered side is the care completed for that carer inside the run's own period, priced at the
rate in force on each delivery day, which is how the run was built in the first place. A gap is a
lead rather than an accusation: travel and waiting are paid and not delivered, and a run can be
right with a gap.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.domain import payroll
from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import carers as carer_store
from rotessa.store import pay_lines as pay_line_store
from rotessa.store import visits as visit_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class RunVariance:
    """One pay run's minutes and money against the care delivered behind it."""

    carer_reference: str
    carer_name: str
    period_start: date
    period_end: date
    paid_minutes: int
    delivered_minutes: int
    amount_cents: int
    delivered_cents: int

    @property
    def gap_minutes(self) -> int:
        """Minutes paid for beyond the minutes delivered; nothing when delivery ran ahead."""
        return max(self.paid_minutes - self.delivered_minutes, 0)

    @property
    def gap_cents(self) -> int:
        """Money paid beyond the pay the delivered care came to."""
        return max(self.amount_cents - self.delivered_cents, 0)


@dataclass(frozen=True, slots=True)
class PayVariance:
    """Every pay run in the window with a gap, the widest first."""

    rows: tuple[RunVariance, ...]

    @property
    def gap_minutes(self) -> int:
        return sum(row.gap_minutes for row in self.rows)

    @property
    def gap_cents(self) -> int:
        return sum(row.gap_cents for row in self.rows)


def pay_variance(database: Database, *, start: date, end: date) -> PayVariance:
    """Each pay run's minutes and money against the care delivered behind it."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    rows: list[RunVariance] = []
    for line in pay_line_store.pay_lines_in(database, start=start, end=end):
        carer = carer_store.get(database, line.carer_id)
        delivered = visit_store.between(
            database,
            start=line.period_start,
            end=line.period_end,
            states=(VisitState.COMPLETED,),
        )
        theirs = [visit for visit in delivered if visit.carer_id == carer.id]
        run = RunVariance(
            carer_reference=carer.reference,
            carer_name=carer.name,
            period_start=line.period_start,
            period_end=line.period_end,
            paid_minutes=line.minutes,
            delivered_minutes=sum(visit.minutes_delivered or 0 for visit in theirs),
            amount_cents=line.amount_cents,
            delivered_cents=payroll.pay_for(database, carer, theirs) if theirs else 0,
        )
        if run.gap_minutes or run.gap_cents:
            rows.append(run)
    return PayVariance(
        rows=tuple(
            sorted(rows, key=lambda row: (-row.gap_cents, -row.gap_minutes, row.carer_reference))
        )
    )
