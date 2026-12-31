"""A day is the operator's day, not the day the timestamp falls on in UTC.

A visit finished at half past midnight in Cairo is stamped 21:30 UTC the evening before. Reading
the day off the UTC instant puts that care on the wrong date: the report for today does not see
it, and the visit looks like it happened before the day it was booked for. The clock converts an
instant to the operator's calendar, and every rule that asks what day it is goes through it.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import visits as visit_service
from rotessa.errors import RuleError
from rotessa.specs.enums import VisitState
from rotessa.store.database import Database
from tests.factories import a_visit

CAIRO = timezone(timedelta(hours=2))
MONDAY = date(2026, 3, 16)
CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))
# 00:30 on Tuesday in Cairo is 22:30 on Monday in UTC.
LATE = datetime(2026, 3, 16, 22, 30, tzinfo=timezone.utc)


def test_a_visit_after_local_midnight_is_on_its_own_day(database: Database, seeded: None) -> None:
    visit = a_visit(database, LATE, day_on=MONDAY, state=VisitState.ASSIGNED)
    clock = FrozenClock(LATE, local_zone=CAIRO)

    with pytest.raises(RuleError, match="scheduled day"):
        visit_service.start(database, clock, visit_id=visit.id, actor="carer")
    tuesday = a_visit(database, LATE, day_on=clock.today(), state=VisitState.ASSIGNED)
    started = visit_service.start(database, clock, visit_id=tuesday.id, actor="carer")
    assert started.state is VisitState.IN_PROGRESS


def test_the_utc_day_would_have_refused_it(database: Database, seeded: None) -> None:
    """The guard is real: read in UTC, the same start is the day before the visit."""
    visit = a_visit(database, LATE, day_on=MONDAY, state=VisitState.ASSIGNED)
    utc_clock = FrozenClock(LATE)

    with pytest.raises(RuleError):
        visit_service.start(
            database, utc_clock, visit_id=visit.id, actor="carer", at=LATE - timedelta(days=1)
        )


def test_the_clock_reports_the_operator_day() -> None:
    clock = FrozenClock(LATE, local_zone=CAIRO)

    assert clock.today() == date(2026, 3, 17)
    assert clock.local(clock.now()).date() == date(2026, 3, 17)
    assert clock.local(clock.now()).hour == 0


def test_a_pay_line_voided_after_local_midnight_is_that_morning(
    database: Database, seeded: None
) -> None:
    """The void is bucketed by the operator's day, not by the UTC day it fell on."""
    from rotessa.store import pay_lines as pay_store

    pay_store.insert_pay_line(
        database,
        pay_store.pay_line_to_record(
            {
                "id": "pay_voided",
                "carer_id": "car_1",
                "period_start": "2026-03-09",
                "period_end": "2026-03-15",
                "visits": 1,
                "minutes": 60,
                "amount_cents": 3000,
                "created_at": CLOCK.now().isoformat(),
                "created_by": "manager",
                "paid_on": None,
                "paid_by": None,
                "payment_reference": None,
            }
        ),
    )
    pay_store.void_pay_lines(
        database,
        period_start=date(2026, 3, 9),
        period_end=date(2026, 3, 15),
        voided_by="manager",
        reason="wrong week",
        at=LATE.isoformat(),
    )

    on_the_morning = pay_store.voided_between(
        database, start=date(2026, 3, 17), end=date(2026, 3, 17), zone=CAIRO
    )
    in_utc = pay_store.voided_between(database, start=date(2026, 3, 16), end=date(2026, 3, 16))

    assert [row[0] for row in on_the_morning] == [date(2026, 3, 17)]
    assert [row[0] for row in in_utc] == [date(2026, 3, 16)]


def test_a_carer_who_joined_after_local_midnight_has_joined_that_day(
    database: Database, seeded: None
) -> None:
    """Tenure is counted from the operator's day, so the first morning is not lost."""
    from rotessa.domain import carer_tenure

    database.execute("UPDATE carers SET created_at = ? WHERE id = ?", (LATE.isoformat(), "car_1"))

    in_cairo = carer_tenure.carer_tenure(
        database, start=date(2026, 3, 1), end=date(2026, 3, 31), zone=CAIRO
    )
    in_utc = carer_tenure.carer_tenure(database, start=date(2026, 3, 1), end=date(2026, 3, 31))

    assert in_cairo.rows[0].joined_on == date(2026, 3, 17)
    assert in_utc.rows[0].joined_on == date(2026, 3, 16)


def test_a_complaint_received_this_morning_is_not_in_the_future(
    database: Database, seeded: None
) -> None:
    """The guard compares against the operator's day, so this morning is not tomorrow."""
    from rotessa.domain import complaints as complaint_service

    clock = FrozenClock(LATE, local_zone=CAIRO)

    complaint = complaint_service.record(
        database,
        clock,
        reference="CMP-1",
        raised_by="family",
        received_on=date(2026, 3, 17),
        summary="the carer was late on Tuesday morning",
        actor="manager",
    )

    assert complaint.received_on == date(2026, 3, 17)


def test_a_late_start_is_measured_on_the_operator_clock(database: Database, seeded: None) -> None:
    """The lateness report reads the hour the carer actually started, not the UTC hour."""
    from rotessa.domain import reports
    from rotessa.store import visits as visit_store

    visit = a_visit(database, LATE, day_on=date(2026, 3, 17), state=VisitState.ASSIGNED)
    visit_store.update(
        database,
        visit.id,
        {
            "window_start_minute": 0,
            "window_end_minute": 10,
            "started_at": LATE.isoformat(),
            "state": "in_progress",
        },
    )

    in_cairo = reports.lateness(
        database, start=date(2026, 3, 17), end=date(2026, 3, 17), zone=CAIRO
    )
    in_utc = reports.lateness(database, start=date(2026, 3, 16), end=date(2026, 3, 17))

    assert in_cairo[0].started_at_minute == 30
    assert in_cairo[0].late_minutes == 20
    assert in_utc[0].started_at_minute == 1350


def test_an_early_start_is_measured_on_the_operator_clock(database: Database, seeded: None) -> None:
    """A visit that began at 00:30 local is early by its own clock, not by the UTC hour."""
    from rotessa.domain import early_start
    from rotessa.store import visits as visit_store

    visit = a_visit(database, LATE, day_on=date(2026, 3, 17), state=VisitState.ASSIGNED)
    visit_store.update(
        database,
        visit.id,
        {
            "window_start_minute": 60,
            "window_end_minute": 120,
            "started_at": LATE.isoformat(),
            "state": "completed",
        },
    )

    in_cairo = early_start.early_starts(
        database, start=date(2026, 3, 17), end=date(2026, 3, 17), zone=CAIRO
    )
    in_utc = early_start.early_starts(database, start=date(2026, 3, 17), end=date(2026, 3, 17))

    assert in_cairo[0].started_at_minute == 30
    assert in_cairo[0].early_minutes == 30
    assert in_utc == []
