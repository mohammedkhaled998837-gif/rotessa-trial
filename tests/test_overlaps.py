"""Visits one carer is booked on at the same time, and what the clash costs.

A pair is read from the booked windows in the states where somebody was expected, so a gap in
the rota is not a clash and a visit nobody is on cannot make one.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import overlaps
from rotessa.errors import InputError
from rotessa.specs.enums import VisitState
from rotessa.store import visits as visit_store
from rotessa.store.database import Database
from rotessa.store.records import Visit
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, CLIENT_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 3, 1), "end": date(2026, 3, 31)}


def a_visit_at(
    database: Database,
    *,
    day_on: date,
    starts: int,
    ends: int,
    state: VisitState = VisitState.ASSIGNED,
    carer_id: str | None = CARER_ID,
    client_id: str = CLIENT_ID,
) -> Visit:
    """One visit with a window of its own, so two of them can be read against each other."""
    now = CLOCK.now()
    visit = Visit(
        id=f"vis_{day_on.isoformat()}_{starts}_{ends}_{client_id}",
        client_id=client_id,
        plan_visit_id=None,
        carer_id=None if state is VisitState.PLANNED else carer_id,
        visit_date=day_on,
        window_start_minute=starts,
        window_end_minute=ends,
        duration_minutes=ends - starts,
        task="personal care",
        required_skill=None,
        state=state,
        started_at=None if state is VisitState.PLANNED else now,
        completed_at=now if state is VisitState.COMPLETED else None,
        minutes_delivered=ends - starts if state is VisitState.COMPLETED else None,
        outcome_note="",
        created_at=now,
        updated_at=now,
    )
    visit_store.insert(database, visit)
    return visit


def test_two_visits_that_share_an_hour_are_one_pair(database: Database, seeded: None) -> None:
    a_visit_at(database, day_on=date(2026, 3, 2), starts=9 * 60, ends=10 * 60 + 30)
    a_visit_at(database, day_on=date(2026, 3, 2), starts=10 * 60, ends=11 * 60)

    report = overlaps.overlaps(database, **WINDOW)

    assert len(report.rows) == 1
    assert report.rows[0].minutes == 30
    assert report.rows[0].first_window == "09:00-10:30"
    assert report.rows[0].second_window == "10:00-11:00"
    assert report.rows[0].carer_reference == "CAR-001"
    assert report.minutes == 30


def test_visits_that_only_touch_are_not_a_clash(database: Database, seeded: None) -> None:
    a_visit_at(database, day_on=date(2026, 3, 2), starts=9 * 60, ends=10 * 60)
    a_visit_at(database, day_on=date(2026, 3, 2), starts=10 * 60, ends=11 * 60)

    assert overlaps.overlaps(database, **WINDOW).rows == ()


def test_a_visit_nobody_is_on_cannot_clash(database: Database, seeded: None) -> None:
    a_visit_at(database, day_on=date(2026, 3, 2), starts=9 * 60, ends=11 * 60)
    a_visit_at(
        database, day_on=date(2026, 3, 2), starts=10 * 60, ends=12 * 60, state=VisitState.PLANNED
    )

    assert overlaps.overlaps(database, **WINDOW).rows == ()


def test_visits_on_different_days_are_not_a_clash(database: Database, seeded: None) -> None:
    a_visit_at(database, day_on=date(2026, 3, 2), starts=9 * 60, ends=11 * 60)
    a_visit_at(database, day_on=date(2026, 3, 3), starts=9 * 60, ends=11 * 60)

    assert overlaps.overlaps(database, **WINDOW).rows == ()


def test_the_shared_minutes_are_priced_at_the_carers_rate(database: Database, seeded: None) -> None:
    a_visit_at(database, day_on=date(2026, 3, 2), starts=9 * 60, ends=10 * 60 + 30)
    a_visit_at(database, day_on=date(2026, 3, 2), starts=10 * 60, ends=11 * 60)

    report = overlaps.overlaps(database, **WINDOW)

    assert report.rows[0].pay_cents == 750
    assert report.pay_cents == 750
    assert report.carers == 1


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        overlaps.overlaps(database, start=date(2026, 4, 1), end=date(2026, 3, 1))


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(capsys, "report", "overlaps", "--from", "2026-03-01", "--to", "2026-03-31")

    assert rows == []


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys, "report", "overlaps", "--from", "2026-03-01", "--to", "2026-03-31", "--csv"
    )

    assert status == 0
    assert out.splitlines()[0] == (
        "carer_reference,carer_name,day,first_client,first_window,second_client,"
        "second_window,minutes,pay_cents"
    )
