"""Paying carers for the care they delivered.

Pay reads the same completed visits the invoice reads. The two never share a
rate: a funder's contract and a carer's contract are separate agreements, and
the only number they share is the minute that was actually worked.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date, timedelta

from rotessa.domain import rates
from rotessa.domain.base import Clock, InputError, RuleError, journal, new_id
from rotessa.domain.funding import charge_for, delivered_minutes
from rotessa.domain.parties import require_carer
from rotessa.domain.timeline import refuse_future
from rotessa.money import round_half_away
from rotessa.store import carers as carer_store
from rotessa.store import pay_corrections
from rotessa.store import pay_lines as pay_line_store
from rotessa.store import rates as rate_store
from rotessa.store import visits as visit_store
from rotessa.store.coerce import store_instant
from rotessa.store.database import Database
from rotessa.store.records import Carer, CarerRate, PayLine, Visit


def schedule_rate(
    database: Database,
    clock: Clock,
    *,
    carer_reference: str,
    effective_from: date,
    pay_rate_cents: int,
    actor: str,
    note: str = "",
) -> CarerRate:
    """Schedule a pay rise, priced from the day it starts."""
    carer = require_carer(database, carer_reference)
    return rates.record_rate(
        database,
        clock,
        rate_store.CARER_SCHEDULE,
        carer.id,
        audit=rates.Audit("carer.rate", "carer", carer.reference),
        effective_from=effective_from,
        rate_cents=pay_rate_cents,
        actor=actor,
        note=note,
        make_row=lambda rate_id, day_on, cents, text: CarerRate(
            id=rate_id,
            carer_id=carer.id,
            effective_from=day_on,
            pay_rate_cents=cents,
            note=text,
            created_at=clock.now(),
            created_by=actor,
        ),
    )


def pay_for(database: Database, carer: Carer, visits: list[Visit]) -> int:
    """What these visits earn at the rate in force on each delivery day."""
    by_day: dict[date, int] = {}
    for visit in visits:
        by_day[visit.visit_date] = by_day.get(visit.visit_date, 0) + delivered_minutes(visit)
    total = 0
    for day_on, minutes in sorted(by_day.items()):
        rate = rate_store.rate_on(
            database,
            rate_store.CARER_SCHEDULE,
            carer.id,
            day_on,
            fallback_cents=carer.pay_rate_cents,
        )
        total += charge_for(minutes, rate)
    return total


@dataclass(frozen=True, slots=True)
class UnpaidRun:
    """One carer's pay for one period, still waiting to be paid out."""

    carer_reference: str
    period_start: date
    period_end: date
    minutes: int
    amount_cents: int
    days_since_period_end: int


#: Days after a period ends before an unpaid run is chased.
UNPAID_GRACE_DAYS = 14


def _check_period(period_start: date, period_end: date) -> None:
    """A period that runs backwards is a typo, not an empty run."""
    if period_end < period_start:
        raise InputError(
            "the pay period ends before it starts",
            context={"start": period_start.isoformat(), "end": period_end.isoformat()},
        )


def _live_run(database: Database, period_start: date, period_end: date) -> list[PayLine]:
    """The live lines of a period, or a refusal saying there is no run.

    Voiding and paying both start by asking the same question, and both are
    worse than useless when the answer is nothing: a silent zero would tell a
    coordinator the money is handled.
    """
    live = pay_line_store.pay_lines_for_period(
        database, period_start=period_start, period_end=period_end
    )
    if not live:
        raise RuleError(
            "there is no live pay run for that period",
            hint="run it first, or check the dates",
            context={"period": f"{period_start.isoformat()}..{period_end.isoformat()}"},
        )
    return live


def void_run(
    database: Database,
    clock: Clock,
    *,
    period_start: date,
    period_end: date,
    reason: str,
    actor: str,
) -> int:
    """Withdraw a pay run so the period can be paid again.

    The lines stay: who withdrew them, when and why is written on the row and in
    the journal. A deleted payment is one nobody can explain a year later.
    """
    if not reason.strip():
        raise InputError("voiding a pay run needs a reason", hint="pass --reason")
    _check_period(period_start, period_end)
    live = _live_run(database, period_start, period_end)
    paid = [line for line in live if line.paid_on is not None]
    if paid:
        raise RuleError(
            f"{len(paid)} carer(s) in that period have already been paid",
            hint="money that has left the account is corrected, not withdrawn",
            context={"period": f"{period_start.isoformat()}..{period_end.isoformat()}"},
        )
    with database.transaction():
        withdrawn = pay_line_store.void_pay_lines(
            database,
            period_start=period_start,
            period_end=period_end,
            voided_by=actor,
            reason=reason.strip(),
            at=store_instant(clock.now()),
        )
        journal(
            database,
            clock,
            actor,
            action="pay.void",
            entity="pay_period",
            entity_id=f"{period_start.isoformat()}..{period_end.isoformat()}",
            detail={"lines": withdrawn, "reason": reason.strip()},
        )
    return withdrawn


def mark_paid(
    database: Database,
    clock: Clock,
    *,
    period_start: date,
    period_end: date,
    actor: str,
    paid_on: date | None = None,
    reference: str = "",
) -> int:
    """Record that the live lines of a period were paid out.

    A run that has already been paid in full has nothing left to record, and a
    run that does not exist is a mistake worth naming rather than a silent zero.
    """
    _check_period(period_start, period_end)
    day = paid_on or clock.today()
    refuse_future(
        day,
        today=clock.today(),
        field="paid_on",
        message="a pay run payment cannot be dated in the future",
    )
    live = _live_run(database, period_start, period_end)
    outstanding = [line for line in live if line.paid_on is None]
    if not outstanding:
        raise RuleError(
            "every line in that period is already paid",
            context={"period": f"{period_start.isoformat()}..{period_end.isoformat()}"},
        )
    if day < period_end:
        raise InputError(
            "a pay run cannot be paid before its period ends",
            context={"period_end": period_end.isoformat(), "paid_on": day.isoformat()},
        )
    cleaned = reference.strip() or None
    with database.transaction():
        count = pay_line_store.mark_paid(
            database,
            period_start=period_start,
            period_end=period_end,
            paid_on=day,
            paid_by=actor,
            reference=cleaned,
        )
        journal(
            database,
            clock,
            actor,
            action="pay.paid",
            entity="pay_run",
            entity_id=f"{period_start.isoformat()}..{period_end.isoformat()}",
            detail={"lines": str(count), "paid_on": day.isoformat(), "reference": cleaned or ""},
        )
    return count


@dataclass(frozen=True, slots=True)
class OpenPayroll:
    overdue: list[UnpaidRun]
    by_chase_date: dict[date, int]


def unpaid_runs(
    database: Database, *, as_of: date, grace_days: int = UNPAID_GRACE_DAYS
) -> list[UnpaidRun]:
    """Pay lines whose period ended long enough ago that somebody should chase.

    The grace period exists because a run is paid days after its period ends in
    any working agency; reporting every line the morning after would train the
    reader to ignore the page.
    """
    return open_payroll(database, as_of=as_of, grace_days=grace_days).overdue


def open_payroll(
    database: Database, *, as_of: date, grace_days: int = UNPAID_GRACE_DAYS
) -> OpenPayroll:
    """Keep recent pay separate from the lines already due for chasing."""
    recent: dict[date, int] = {}
    cutoff = as_of - timedelta(days=grace_days)
    rows: list[UnpaidRun] = []
    for line in pay_line_store.unpaid_pay_lines(database, as_of=as_of):
        if line.period_end > cutoff:
            chase_on = line.period_end + timedelta(days=grace_days)
            recent[chase_on] = recent.get(chase_on, 0) + line.amount_cents
            continue
        carer = carer_store.get(database, line.carer_id)
        rows.append(
            UnpaidRun(
                carer_reference=carer.reference,
                period_start=line.period_start,
                period_end=line.period_end,
                minutes=line.minutes,
                amount_cents=line.amount_cents,
                days_since_period_end=(as_of - line.period_end).days,
            )
        )
    return OpenPayroll(rows, recent)


def run_pay(
    database: Database,
    clock: Clock,
    *,
    period_start: date,
    period_end: date,
    actor: str,
) -> list[PayLine]:
    """Create a pay line per carer for the visits they completed."""
    _check_period(period_start, period_end)
    with database.transaction():
        existing = pay_line_store.pay_lines_for_period(
            database, period_start=period_start, period_end=period_end
        )
        if existing:
            raise RuleError(
                "that pay period has already been run",
                hint="pay lines are created once per period; void the run instead of repeating it",
                context={"period": f"{period_start.isoformat()}..{period_end.isoformat()}"},
            )
        completed = visit_store.completed_between(
            database, start=period_start, end=period_end, latest=True
        )
        by_carer: dict[str, list[Visit]] = {}
        for visit in completed:
            if visit.carer_id is None:
                continue
            by_carer.setdefault(visit.carer_id, []).append(visit)
        lines: list[PayLine] = []
        now = clock.now()
        for carer_id, visits in sorted(by_carer.items()):
            carer = carer_store.get(database, carer_id)
            minutes = sum(delivered_minutes(visit) for visit in visits)
            line = PayLine(
                id=new_id("pyl", instant=now),
                carer_id=carer.id,
                period_start=period_start,
                period_end=period_end,
                visits=len(visits),
                minutes=minutes,
                amount_cents=pay_for(database, carer, visits),
                created_at=now,
                created_by=actor,
            )
            pay_line_store.insert_pay_line(database, line)
            lines.append(line)
        for correction in pay_corrections.pending(database, period_end):
            minutes = correction["minutes"]
            rate = correction["rate_cents"]
            line = PayLine(
                id=new_id("pyl", instant=now),
                carer_id=correction["carer_id"],
                period_start=period_start,
                period_end=period_end,
                visits=0,
                minutes=minutes,
                amount_cents=round_half_away(minutes * rate, 60),
                created_at=now,
                created_by=actor,
                correction_id=correction["id"],
                corrected_on=date.fromisoformat(correction["posted_on"]),
                visit_id=correction["visit_id"],
                rate_cents=rate,
            )
            pay_line_store.insert_pay_line(database, line)
            lines.append(line)
        journal(
            database,
            clock,
            actor,
            action="pay.run",
            entity="pay_period",
            entity_id=f"{period_start.isoformat()}..{period_end.isoformat()}",
            detail={
                "carers": len({line.carer_id for line in lines}),
                "period_end": period_end.isoformat(),
            },
        )
    return lines


@dataclass(frozen=True, slots=True)
class PayVariance:
    """One carer whose pay line no longer matches the visits behind it."""

    carer_reference: str
    paid_minutes: int
    delivered_minutes: int
    paid_cents: int
    owed_cents: int

    @property
    def minutes_difference(self) -> int:
        return self.delivered_minutes - self.paid_minutes

    @property
    def cents_difference(self) -> int:
        return self.owed_cents - self.paid_cents


def variance(database: Database, *, period_start: date, period_end: date) -> list[PayVariance]:
    """Where a live pay run no longer matches the visits it was made from.

    A visit can be corrected or cancelled after the run was paid, and the run does
    not change itself: the pay line is a record of what was decided, not a live
    total. That leaves the agency owing a carer money, or having paid too much, and
    nothing said so. This says so, carer by carer, and pays nothing.
    """
    _check_period(period_start, period_end)
    lines = _live_run(database, period_start, period_end)
    found: list[PayVariance] = []
    for line in lines:
        carer = carer_store.get(database, line.carer_id)
        minutes, owed = expected_pay(database, carer, period_start, period_end, line.correction_id)
        if owed == line.amount_cents and minutes == line.minutes:
            continue
        found.append(
            PayVariance(
                carer_reference=carer.reference,
                paid_minutes=line.minutes,
                delivered_minutes=minutes,
                paid_cents=line.amount_cents,
                owed_cents=owed,
            )
        )
    found.sort(key=lambda row: row.carer_reference)
    return found


def expected_pay(
    database: Database, carer: Carer, start: date, end: date, correction_id: str | None
) -> tuple[int, int]:
    """Price the run from its own visits, leaving paid corrections on their separate lines."""
    if correction_id:
        minutes, rate = pay_corrections.adjustment(database, correction_id)
        return minutes, round_half_away(minutes * rate, 60)
    original = pay_corrections.original_minutes(database, carer.id, start, end)
    visits = [
        replace(v, minutes_delivered=original[v.id]) if v.id in original else v
        for v in visit_store.completed_between(database, start=start, end=end, latest=True)
        if v.carer_id == carer.id
    ]
    return sum(delivered_minutes(v) for v in visits), pay_for(database, carer, visits)


def expected_at_rate(
    database: Database,
    carer: Carer,
    start: date,
    end: date,
    correction_id: str | None,
    minutes: int,
) -> int:
    """Reprice the same days as payroll, with a fallback for imported lines without visits."""
    worked, expected = expected_pay(database, carer, start, end, correction_id)
    if worked or correction_id:
        return expected
    rate = rate_store.rate_on(
        database, rate_store.CARER_SCHEDULE, carer.id, end, fallback_cents=carer.pay_rate_cents
    )
    return charge_for(minutes, rate)
