"""The life of one visit: assigned, started, completed, missed or cancelled.

The rule that matters here is that a visit ends in exactly one of two ways,
and the difference is money and compliance. A completed visit is billable and
payable; a missed visit is a recorded failure with a reason. Neither can be
reached from the other, and a visit cannot be completed without saying how
many minutes were actually delivered, because that is the number the invoice
and the pay line both use.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone

from rotessa.clock import UTC, Clock
from rotessa.domain.base import new_id
from rotessa.domain.journal import journal
from rotessa.domain.payments import withdrawal_hint
from rotessa.domain.publication import require_republish
from rotessa.domain.timeframe import minute_of_day
from rotessa.domain.timeline import refuse_future
from rotessa.errors import InputError, RuleError
from rotessa.specs.enums import VisitState
from rotessa.specs.transitions import VISIT_MOVES, require_transition
from rotessa.store import (
    billing_reports,
    carers,
    parties,
    pay_corrections,
    pay_lines,
    rates,
    refunds,
)
from rotessa.store import visits as visit_store
from rotessa.store.coerce import store_instant
from rotessa.store.database import Database
from rotessa.store.records import Visit
from rotessa.store.settings import int_setting

#: Minutes a visit may fall short of its booking before it needs explaining.
SHORTFALL_GRACE_MINUTES = 15
#: How far past a booking a visit may run before it needs explaining.
OVERRUN_GRACE_MINUTES = 30


def shortfall_is_material(duration_minutes: int, delivered_minutes: int) -> bool:
    """Whether delivering this much of a booking falls short by more than rounding.

    Five minutes short is rounding and nobody should have to explain it; a quarter of
    the booking is care that did not happen. The completion rule and the report that
    counts short visits read the same line, so a visit that needed a reason is exactly
    the visit the report lists.
    """
    missing = duration_minutes - delivered_minutes
    return missing > max(SHORTFALL_GRACE_MINUTES, duration_minutes // 10)


def overrun_is_material(duration_minutes: int, delivered_minutes: int) -> bool:
    """Whether delivering this much more than a booking is more than the carer staying on.

    A few minutes over is a carer finishing a cup of tea. Twice the booking, or an hour past it,
    is care nobody scheduled and money the funder will be asked for, so it needs the sentence
    that explains it before it is written down.
    """
    over = delivered_minutes - duration_minutes
    return over > max(OVERRUN_GRACE_MINUTES, duration_minutes)


def delivered_minutes(visit: Visit) -> int:
    """What a visit actually delivered, which is its booking until it is closed."""
    if visit.minutes_delivered is not None:
        return visit.minutes_delivered
    return visit.duration_minutes


def shortfall_minutes(visit: Visit) -> int:
    """How many minutes a visit delivered short of what it was booked for."""
    return max(visit.duration_minutes - delivered_minutes(visit), 0)


def is_short(visit: Visit) -> bool:
    """Whether a visit fell short by more than rounding."""
    return shortfall_is_material(visit.duration_minutes, delivered_minutes(visit))


def _move(
    database: Database,
    clock: Clock,
    visit: Visit,
    target: VisitState,
    *,
    actor: str,
    changes: dict[str, object] | None = None,
    detail: dict[str, object] | None = None,
) -> None:
    """Move one visit to its next state, with its audit entry, in one transaction."""
    require_transition(visit.state, target, VISIT_MOVES, entity="visit")
    payload: dict[str, object] = {
        "state": str(target),
        "updated_at": store_instant(clock.now()),
    }
    if changes:
        payload.update(changes)
    with database.transaction():
        visit_store.update(database, visit.id, payload, expected_updated_at=visit.updated_at)
        journal(
            database,
            clock,
            actor,
            action=f"visit.{target.value}",
            entity="visit",
            entity_id=visit.id,
            detail={
                "from": str(visit.state),
                "date": visit.visit_date.isoformat(),
                **(detail or {}),
            },
        )


def _grace_minutes(database: Database) -> int:
    return int_setting(database, "visit.missed_grace_minutes")


def start(
    database: Database,
    clock: Clock,
    *,
    visit_id: str,
    actor: str,
    at: datetime | None = None,
    at_minute: int | None = None,
    allow_late: bool = False,
) -> Visit:
    """Mark a visit as under way, which requires a carer to be on it.

    Starting a visit long after its window closed is not impossible - care is
    delivered when people are there - but it has to be deliberate, because a
    visit started four hours late is usually a visit that should have been
    recorded as missed instead. The grace window is a setting, and the override
    is a flag, so the decision is visible in the command that took it.

    ``at_minute`` is the minute of the visit's own day the care began, for a
    visit that is written up after that day has ended.
    """
    visit = visit_store.get(database, visit_id)
    if visit.carer_id is None:
        raise RuleError(
            "a visit cannot start before a carer is assigned",
            hint="assign a carer first: rotessa visit assign",
            context={"visit_id": visit.id},
        )
    if at_minute is not None:
        midnight = datetime.combine(visit.visit_date, time(), tzinfo=clock.zone())
        at = midnight + timedelta(minutes=at_minute)
    moment = clock.local(at or clock.now())
    refuse_future(
        moment.date(),
        today=clock.today(),
        field="started_at",
        message="a visit cannot start in the future",
    )
    if moment > clock.now():
        raise InputError("a visit cannot start in the future")
    if moment.date() < visit.visit_date:
        raise RuleError(
            "a visit cannot start before the day it is scheduled for",
            hint=f"this visit is dated {visit.visit_date.isoformat()}",
            context={"visit_id": visit.id},
        )
    if moment.date() > visit.visit_date:
        raise RuleError(
            f"a visit can only start on its scheduled day, {visit.visit_date}",
            hint="if the care did happen, give the time it began: --at 09:05",
            context={"visit_id": visit.id},
        )
    grace = _grace_minutes(database)
    minutes_into_day = moment.hour * 60 + moment.minute
    latest = visit.window_end_minute + grace
    if minutes_into_day > latest and not allow_late:
        raise RuleError(
            "the visit window closed long ago",
            hint="record it as missed, or start it with --late if the care did happen",
            context={
                "visit_id": visit.id,
                "window": visit.window,
                "grace_minutes": str(grace),
            },
        )
    _move(
        database,
        clock,
        visit,
        VisitState.IN_PROGRESS,
        actor=actor,
        changes={"started_at": store_instant(moment)},
        detail={"late": allow_late and minutes_into_day > latest},
    )
    return visit_store.get(database, visit.id)


def complete(
    database: Database,
    clock: Clock,
    *,
    visit_id: str,
    actor: str,
    minutes_delivered: int | None = None,
    note: str | None = None,
    at: datetime | None = None,
    allow_short: bool = False,
    allow_long: bool = False,
) -> Visit:
    """Close a visit with the minutes actually delivered.

    A visit that delivered materially less than it was booked for is a question
    the funder will ask, so it needs the sentence that answers it. Five minutes
    short is rounding and nobody should have to explain it; a quarter of the
    booking is care that did not happen. Delivering more is allowed without
    ceremony: the carer stayed because the client needed them, and the invoice
    prices what was delivered either way.
    """
    visit = visit_store.get(database, visit_id)
    delivered = visit.duration_minutes if minutes_delivered is None else minutes_delivered
    if delivered < 0:
        raise InputError(
            "minutes delivered cannot be negative",
            context={"visit_id": visit.id, "minutes": str(delivered)},
        )
    if delivered > 24 * 60:
        raise InputError(
            "a visit cannot deliver more than a day of minutes",
            context={"visit_id": visit.id, "minutes": str(delivered)},
        )
    short = shortfall_is_material(visit.duration_minutes, delivered)
    if short and not allow_short and not (note and note.strip()):
        raise RuleError(
            f"the visit delivered {delivered} of {visit.duration_minutes} booked minutes",
            hint="say why with --note, or pass --allow-short if there is nothing to add",
            context={"visit_id": visit.id, "minutes": str(delivered)},
        )
    long = overrun_is_material(visit.duration_minutes, delivered)
    if long and not allow_long and not (note and note.strip()):
        raise RuleError(
            f"the visit delivered {delivered} minutes against {visit.duration_minutes} booked",
            hint=(
                "say why with --note, or pass --allow-long if the carer simply stayed; "
                "the funder is billed for every minute of it"
            ),
            context={"visit_id": visit.id, "minutes": str(delivered)},
        )
    moment = at or clock.now()
    refuse_future(
        clock.local(moment).date(),
        today=clock.today(),
        field="completed_at",
        message="a visit cannot be completed in the future",
    )
    client = parties.get_client(database, visit.client_id)
    covered = billing_reports.overlapping_period_invoice(
        database,
        funder_id=client.funder_id,
        period_start=visit.visit_date,
        period_end=visit.visit_date,
    )
    if covered is not None:
        raise RuleError(
            "the visit falls in a period already invoiced",
            hint="correct the invoice before adding care to that period",
            context={"invoice": covered.number, "visit_id": visit.id},
        )
    _move(
        database,
        clock,
        visit,
        VisitState.COMPLETED,
        actor=actor,
        changes={
            "completed_at": store_instant(moment),
            "minutes_delivered": delivered,
            "outcome_note": None if note is None else note.strip() or None,
        },
        detail={"short": short, "long": long, "minutes": delivered},
    )
    return visit_store.get(database, visit.id)


def correct_minutes(
    database: Database, clock: Clock, *, visit_id: str, minutes: int, reason: str, actor: str
) -> Visit:
    """Withdraw live bills and unpaid runs first. Paid runs get a dated adjustment."""
    if not reason.strip() or not 0 <= minutes <= 24 * 60:
        raise InputError("a correction needs a reason and 0 to 1440 delivered minutes")
    with database.transaction():
        visit = visit_store.get(database, visit_id)
        if visit.state is not VisitState.COMPLETED:
            raise RuleError("only a completed visit can be corrected")
        client = parties.get_client(database, visit.client_id)
        day = visit.visit_date
        bill = billing_reports.overlapping_period_invoice(
            database, funder_id=client.funder_id, period_start=day, period_end=day
        )
        blockers = [f"invoice {bill.number}"] if bill else []
        paid = []
        for line in pay_lines.covering_between(database, start=day, end=day):
            if line.carer_id != visit.carer_id:
                continue
            period = f"pay run {line.period_start}..{line.period_end}"
            if line.paid_on is None:
                blockers.append(period)
            else:
                paid.append(f"{period} paid on {line.paid_on}")
        if blockers:
            hint = (
                withdrawal_hint(
                    database,
                    bill,
                    refunds.net_received(database, bill.id),
                    unpaid_run=len(blockers) > 1,
                )
                if bill
                else "void the unpaid run before correcting"
            )
            if paid:
                hint += ". " + ", ".join(paid) + " will be adjusted in the next run"
            raise RuleError("the visit is covered by " + " and ".join(blockers), hint=hint)
        difference = minutes - delivered_minutes(visit)
        correction_id = None
        if paid and visit.carer_id and difference:
            carer = carers.get(database, visit.carer_id)
            rate = rates.rate_on(
                database, rates.CARER_SCHEDULE, carer.id, day, fallback_cents=carer.pay_rate_cents
            )
            correction_id = new_id("pco", instant=clock.now())
            pay_corrections.record(
                database, correction_id, visit.id, clock.today(), difference, rate
            )
        visit_store.update(
            database,
            visit.id,
            {"minutes_delivered": minutes, "updated_at": store_instant(clock.now())},
            expected_updated_at=visit.updated_at,
        )
        journal(
            database,
            clock,
            actor,
            action="visit.correct_minutes",
            entity="visit",
            entity_id=visit.id,
            detail={
                "on": clock.today().isoformat(),
                "before": delivered_minutes(visit),
                "after": minutes,
                "pay_correction": correction_id,
                "reason": reason.strip(),
            },
        )
    return visit_store.get(database, visit.id)


def miss(database: Database, clock: Clock, *, visit_id: str, actor: str, reason: str) -> Visit:
    """Record that the visit did not happen, and why."""
    if not reason.strip():
        raise InputError(
            "a missed visit needs a reason",
            hint="pass --reason so the record explains itself to an inspector",
        )
    visit = visit_store.get(database, visit_id)
    _move(
        database,
        clock,
        visit,
        VisitState.MISSED,
        actor=actor,
        changes={"outcome_note": reason.strip(), "minutes_delivered": 0},
    )
    return visit_store.get(database, visit.id)


def cancel(
    database: Database,
    clock: Clock,
    *,
    visit_id: str,
    actor: str,
    reason: str,
    force: bool = False,
    after_publish: bool = False,
) -> Visit:
    """Call off a visit before it starts, releasing the carer's diary.

    A cancellation inside the notice window is refused unless it is forced.
    Late notice is not the same thing as no visit: a funder treats the two
    differently, so the record should too. Forcing is allowed, because care
    sometimes does stop at short notice, but the actor has to say so.
    """
    if not reason.strip():
        raise InputError("a cancellation needs a reason", hint="pass --reason")
    visit = visit_store.get(database, visit_id)
    require_republish(database, visit.visit_date, told_carers=after_publish)
    notice = cancel_notice_minutes(database)
    if not force and _inside_notice(clock, visit, notice):
        raise RuleError(
            "that visit is inside the cancellation notice window",
            hint=(
                f"cancelling needs {notice} minutes of notice; record it as missed, "
                "or pass --force with a reason"
            ),
            context={"visit_id": visit.id, "notice_minutes": notice},
        )
    _move(
        database,
        clock,
        visit,
        VisitState.CANCELLED,
        actor=actor,
        changes={"outcome_note": reason.strip()},
    )
    return visit_store.get(database, visit.id)


def cancel_notice_minutes(database: Database) -> int:
    """How much notice a cancellation needs, from the settings."""
    return int_setting(database, "visit.cancel_notice_minutes")


def _inside_notice(clock: Clock, visit: Visit, notice_minutes: int) -> bool:
    """Whether the visit starts sooner than the notice period allows."""
    if notice_minutes == 0:
        return False
    now = clock.local(clock.now())
    if visit.visit_date > now.date():
        return False
    if visit.visit_date < now.date():
        return True
    return visit.window_start_minute - minute_of_day(now) < notice_minutes


def overdue(
    database: Database, *, now: datetime, grace_minutes: int, zone: timezone = UTC
) -> list[Visit]:
    """Visits whose window has closed without being completed.

    A visit is overdue once its window end plus the grace period has passed and
    it is still planned, assigned or in progress. The grace period exists
    because a carer finishing late should not be recorded as a failure.
    """
    if grace_minutes < 0:
        raise InputError("grace minutes cannot be negative", context={"grace": str(grace_minutes)})
    local_now = now.astimezone(zone)
    cutoff = minute_of_day(local_now)
    today = local_now.date()
    open_states = [VisitState.PLANNED, VisitState.ASSIGNED, VisitState.IN_PROGRESS]
    rows = visit_store.between(database, start=date.min, end=today, states=open_states)
    return [
        visit
        for visit in rows
        if visit.window_end_minute + grace_minutes
        <= (today - visit.visit_date).days * 1440 + cutoff
    ]
