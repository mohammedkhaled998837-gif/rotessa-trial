"""How many carers a client's delivered care came from.

Continuity is spent a week at a time, so the report counts what the visits say: the carers who
came, how much of the care the most frequent one carried, and how many were new to that client.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import client_continuity as continuity_rules
from rotessa.specs.enums import VisitState
from tests.cli_harness import a_completed_visit, json_ok, run, seed
from tests.factories import a_visit

CLOCK = FrozenClock(datetime(2026, 3, 2, 9, 0, tzinfo=timezone.utc))

MONDAY = date(2026, 3, 2)


def a_second_carer(database) -> None:
    """One more carer on the desk, so a week can be shared between two."""
    from rotessa.specs.enums import CarerStatus, EmploymentType
    from rotessa.store import carers as carer_store
    from rotessa.store.records import Carer

    carer_store.insert(
        database,
        Carer(
            id="car_2",
            reference="CAR-002",
            name="Iris Okafor",
            employment_type=EmploymentType.EMPLOYED,
            contracted_minutes_per_week=900,
            pay_rate_cents=1_500,
            status=CarerStatus.ACTIVE,
            created_at=CLOCK.now(),
            updated_at=CLOCK.now(),
        ),
    )


def test_one_carer_for_every_visit_is_full_continuity(database, seeded):
    for day in (MONDAY, date(2026, 3, 3), date(2026, 3, 4)):
        a_visit(database, CLOCK.now(), day_on=day, minutes=60, state=VisitState.COMPLETED)
    report = continuity_rules.client_continuity(database, start=MONDAY, end=date(2026, 3, 8))
    row = report.rows[0]
    assert row.visits == 3
    assert row.carers == 1
    assert row.top_share_bp == 10_000
    assert row.new_carers == 1


def test_a_second_carer_splits_the_care_and_shows_as_new(database, seeded):
    a_second_carer(database)
    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=60, state=VisitState.COMPLETED)
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 3), minutes=60, state=VisitState.COMPLETED)
    a_visit(
        database,
        CLOCK.now(),
        day_on=date(2026, 3, 4),
        minutes=60,
        state=VisitState.COMPLETED,
        carer_id="car_2",
    )
    row = continuity_rules.client_continuity(database, start=MONDAY, end=date(2026, 3, 8)).rows[0]
    assert row.carers == 2
    assert row.visits == 3
    assert row.top_carer_visits == 2
    assert row.top_share_bp == 6_667
    # Both carers are new: this client's first care at all was delivered in this window.
    assert row.new_carers == 2


def test_a_carer_who_came_before_the_window_is_not_new(database, seeded):
    a_second_carer(database)
    a_visit(
        database,
        CLOCK.now(),
        day_on=date(2026, 2, 23),
        minutes=60,
        state=VisitState.COMPLETED,
        carer_id="car_2",
    )
    a_visit(
        database,
        CLOCK.now(),
        day_on=date(2026, 2, 24),
        minutes=60,
        state=VisitState.COMPLETED,
    )
    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=60, state=VisitState.COMPLETED)
    a_visit(
        database,
        CLOCK.now(),
        day_on=date(2026, 3, 3),
        minutes=60,
        state=VisitState.COMPLETED,
        carer_id="car_2",
    )
    row = continuity_rules.client_continuity(database, start=MONDAY, end=date(2026, 3, 8)).rows[0]
    assert row.carers == 2
    assert row.new_carers == 0


def test_a_planned_visit_neither_breaks_nor_makes_continuity(database, seeded):
    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=60, state=VisitState.COMPLETED)
    a_visit(database, CLOCK.now(), day_on=date(2026, 3, 3), state=VisitState.PLANNED)
    report = continuity_rules.client_continuity(database, start=MONDAY, end=date(2026, 3, 8))
    assert report.rows[0].visits == 1
    assert report.visits == 1


def test_an_empty_window_reports_no_clients(database, seeded):
    report = continuity_rules.client_continuity(database, start=MONDAY, end=date(2026, 3, 8))
    assert report.rows == ()
    assert report.clients == 0


def test_the_cli_prints_the_window_and_its_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    rows = json_ok(
        capsys, "report", "client-continuity", "--from", "2026-03-02", "--to", "2026-03-08"
    )
    assert [row["client_reference"] for row in rows] == ["CLI-0001"]
    status, out, _ = run(
        capsys, "report", "client-continuity", "--from", "2026-03-02", "--to", "2026-03-08", "--csv"
    )
    assert status == 0
    assert out.splitlines()[0] == (
        "client_reference,client_name,visits,carers,top_carer_reference,top_carer_visits,"
        "top_share_bp,new_carers"
    )
